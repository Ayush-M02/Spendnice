"""Shared fixtures: real Postgres and MinIO in containers, set up like the local stack."""

import asyncio
import io
import json
import logging
from collections.abc import AsyncIterator, Callable, Iterator, Mapping

import aioboto3
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy
from tests.support import (
    APP_ORIGIN,
    BREACHED_PASSWORD,
    MINIO_IMAGE,
    DatabaseUrls,
    Outbox,
    ReadLogs,
    SignInAs,
    make_settings,
    migrated_database,
    random_key,
    swapped_state,
)

from spendnice.app_factory import create_app
from spendnice.core.audit import ClientInfo
from spendnice.core.config import Settings
from spendnice.core.db import Database, SessionFactory
from spendnice.core.logging import configure_logging
from spendnice.core.rate_limit import RateLimiter
from spendnice.core.security import hash_password
from spendnice.modules.account import create_account


def pytest_asyncio_loop_factories(
    config: pytest.Config, item: pytest.Item
) -> Mapping[str, Callable[[], asyncio.AbstractEventLoop]]:
    """psycopg cannot run on Windows' default event loop."""
    return {"selector": asyncio.SelectorEventLoop}


@pytest.fixture(scope="session")
def database_urls() -> Iterator[DatabaseUrls]:
    with migrated_database() as urls:
        yield urls


@pytest.fixture(scope="session")
def minio_url() -> Iterator[str]:
    container = (
        DockerContainer(MINIO_IMAGE)
        .with_env("MINIO_ROOT_USER", "minio")
        .with_env("MINIO_ROOT_PASSWORD", "minio-secret")
        # Server-side encryption is refused without a key.
        .with_env("MINIO_KMS_SECRET_KEY", f"test:{random_key()}")
        .with_command("server /data")
        .with_exposed_ports(9000)
        .waiting_for(HttpWaitStrategy(9000, "/minio/health/live"))
    )
    with container:
        yield f"http://{container.get_container_host_ip()}:{container.get_exposed_port(9000)}"


@pytest.fixture(scope="session")
def settings(database_urls: DatabaseUrls, minio_url: str) -> Settings:
    return make_settings(database_url=database_urls.app, s3_endpoint_url=minio_url)


@pytest.fixture(scope="session")
async def database(settings: Settings) -> AsyncIterator[Database]:
    database = Database(str(settings.database_url))
    yield database
    await database.close()


@pytest.fixture
async def session_factory(database: Database) -> AsyncIterator[SessionFactory]:
    """Sessions whose commits land in a transaction that is rolled back after the test."""
    async with database.engine.connect() as connection:
        transaction = await connection.begin()
        yield async_sessionmaker(
            connection,
            class_=AsyncSession,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        await transaction.rollback()


@pytest.fixture(scope="session")
async def bucket(settings: Settings) -> str:
    """Create the bucket, as the stack's `create-bucket` service does."""
    session = aioboto3.Session("minio", "minio-secret", region_name=settings.s3_region)
    async with session.client("s3", endpoint_url=settings.s3_endpoint_url) as client:
        await client.create_bucket(
            Bucket=settings.s3_bucket,
            CreateBucketConfiguration={"LocationConstraint": "ap-south-1"},
        )
    return settings.s3_bucket


@pytest.fixture(scope="session")
async def running_app(settings: Settings, bucket: str) -> AsyncIterator[FastAPI]:
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        yield app


class FakeBreachedPasswords:
    """Stands in for Have I Been Pwned, which tests never call."""

    async def contains(self, password: str) -> bool:
        return password == BREACHED_PASSWORD


@pytest.fixture
def outbox(session_factory: SessionFactory) -> Outbox:
    """The jobs and emails caused by `client`."""
    return Outbox(session_factory)


@pytest.fixture
async def client(
    running_app: FastAPI, session_factory: SessionFactory, outbox: Outbox
) -> AsyncIterator[AsyncClient]:
    """A client that behaves like our own pages and whose writes are rolled back."""
    limiter = RateLimiter(session_factory, b"test")
    with (
        swapped_state(running_app, "session_factory", session_factory),
        swapped_state(running_app, "rate_limiter", limiter),
        swapped_state(running_app, "breached_passwords", FakeBreachedPasswords()),
        swapped_state(running_app, "task_queue", outbox),
    ):
        # https, because the client refuses to send a Secure cookie over http.
        async with AsyncClient(
            transport=ASGITransport(running_app),
            base_url="https://localhost",
            headers={"Origin": APP_ORIGIN},
        ) as client:
            yield client


@pytest.fixture
async def sign_in_as(client: AsyncClient, session_factory: SessionFactory) -> SignInAs:
    """Return a function that signs `client` in as the person named, creating them if new."""
    password = "a short sentence"
    # One hash for everyone: hashing is slow, and the accounts are told apart by email.
    password_hash = await hash_password(password)

    async def sign_in(full_name: str) -> None:
        email = f"{full_name.split()[0].lower()}@example.com"
        async with session_factory() as session, session.begin():
            await create_account(
                session,
                full_name=full_name,
                email=email,
                password_hash=password_hash,
                client=ClientInfo(ip_hash="test", user_agent="test"),
            )
        body = {"email": email, "password": password}
        response = await client.post("/api/v1/auth/sign-in", json=body)
        assert response.status_code == 204

    return sign_in


@pytest.fixture
def log_lines() -> Iterator[ReadLogs]:
    """Return a function giving the JSON log lines written since its last call."""
    root = logging.getLogger()
    previous_handlers = root.handlers
    configure_logging(make_settings(), service="api")
    handler = root.handlers[0]
    assert isinstance(handler, logging.StreamHandler)
    # Not capsys: pytest swaps sys.stdout between fixture setup and the test itself.
    buffer = io.StringIO()
    handler.setStream(buffer)

    def read() -> list[dict[str, object]]:
        lines = buffer.getvalue().splitlines()
        buffer.seek(0)
        buffer.truncate()
        return [json.loads(line) for line in lines]

    yield read
    root.handlers = previous_handlers
