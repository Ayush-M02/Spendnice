"""Helpers for fixtures and tests that need a database or settings of their own."""

import asyncio
import os
import subprocess
import sys
from base64 import b64decode, b64encode
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import asyncpg
from fastapi import FastAPI
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource
from testcontainers.community.postgres import PostgresContainer

from spendnice.core.config import Settings
from spendnice.core.crypto import KeyRing
from spendnice.core.db import SessionFactory
from spendnice.core.email_template import EmailContent
from spendnice.core.mailer import Mailer
from spendnice.core.storage import Storage
from spendnice.core.tasks import TaskArgs, TaskDefinition, TaskQueue, TaskResources

API_ROOT = Path(__file__).parents[1]
INIT_SQL = API_ROOT.parents[1] / "docker" / "postgres" / "init.sql"
POSTGRES_IMAGE = "postgres:18.7"
# The official MinIO images were withdrawn. Same digest as docker-compose.yml.
MINIO_IMAGE = (
    "cgr.dev/chainguard/minio@sha256:"
    "8f5871e8b468f4495c6c25abd7823e8b41dd8e74eb3c6befc0447a22bcb24ad5"
)
# Same version as docker-compose.yml.
MAILPIT_IMAGE = "axllent/mailpit:v1.35.1"
APP_ORIGIN = "http://localhost:8080"
BREACHED_PASSWORD = "known to attackers"

# Production refuses to start with the local mail settings.
PRODUCTION_MAIL = {
    "mail_from": "Spendnice <no-reply@spendnice.in>",
    "smtp_security": "starttls",
    "smtp_username": "user",
    "smtp_password": "secret",
    # Production also refuses a database connection without verified TLS.
    "database_url": "postgresql+asyncpg://app:secret@db.internal/spendnice?ssl=verify-full",
}

type ReadLogs = Callable[[], list[dict[str, object]]]
type SignInAs = Callable[[str], Awaitable[None]]


def random_key() -> str:
    return b64encode(os.urandom(32)).decode()


# One key for the app and the fake worker, which decrypts what the app encrypted.
TEST_ENCRYPTION_KEY = random_key()
TEST_KEY_RING = KeyRing({"k1": b64decode(TEST_ENCRYPTION_KEY)})


class IsolatedSettings(Settings):
    """Settings from arguments alone. Otherwise values from a local .env would be merged in."""

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (init_settings,)


def make_settings(**overrides: object) -> Settings:
    """Valid settings for tests, with any field replaced."""
    values: dict[str, object] = {
        "env": "test",
        "log_level": "INFO",
        "app_origin": APP_ORIGIN,
        "database_url": "postgresql+asyncpg://spendnice_app:spendnice@localhost:1/spendnice",
        "app_encryption_keys": {"k1": TEST_ENCRYPTION_KEY},
        "audit_hash_key": "h" * 40,
        "s3_endpoint_url": "http://localhost:1",
        "s3_region": "ap-south-1",
        "s3_bucket": "spendnice-test",
        "s3_access_key_id": "minio",
        "s3_secret_access_key": "minio-secret",
    }
    return IsolatedSettings.model_validate(values | overrides)


@dataclass(frozen=True)
class DatabaseUrls:
    app: str
    owner: str


def run_alembic(urls: DatabaseUrls, *args: str) -> subprocess.CompletedProcess[str]:
    """Run the Alembic CLI exactly as a developer or the release step would."""
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=API_ROOT,
        env={**os.environ, "ENV": "test", "DATABASE_MIGRATION_URL": urls.owner},
        capture_output=True,
        text=True,
        check=False,
    )


@contextmanager
def swapped_state(app: FastAPI, name: str, value: object) -> Iterator[None]:
    """Replace `app.state.<name>` for a while. monkeypatch cannot undo these attributes."""
    previous = getattr(app.state, name)
    setattr(app.state, name, value)
    try:
        yield
    finally:
        setattr(app.state, name, previous)


@contextmanager
def migrated_database() -> Iterator[DatabaseUrls]:
    """Start Postgres with the same two roles as the real stack, migrated to head."""
    with PostgresContainer(
        POSTGRES_IMAGE, username="postgres", password="postgres", dbname="spendnice"
    ) as container:
        host, port = container.get_container_host_ip(), container.get_exposed_port(5432)

        async def create_roles() -> None:
            connection = await asyncpg.connect(
                host=host, port=port, user="postgres", password="postgres", database="spendnice"
            )
            await connection.execute(INIT_SQL.read_text(encoding="utf-8"))
            await connection.close()

        asyncio.run(create_roles())
        base = f"spendnice@{host}:{port}/spendnice"
        urls = DatabaseUrls(
            app=f"postgresql+asyncpg://spendnice_app:{base}",
            owner=f"postgresql+asyncpg://spendnice_owner:{base}",
        )
        result = run_alembic(urls, "upgrade", "head")
        assert result.returncode == 0, result.stderr
        yield urls


def using(storage: Storage) -> Callable[[], AbstractAsyncContextManager[Storage]]:
    """For tasks that open storage: hands them this one."""

    @asynccontextmanager
    async def open_storage() -> AsyncIterator[Storage]:
        yield storage

    return open_storage


def no_storage() -> AbstractAsyncContextManager[Storage]:
    """For tasks that must not touch storage."""
    raise AssertionError("this task should not open storage")


class FakeMailer(Mailer):
    """Keeps emails instead of sending them."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, EmailContent]] = []

    async def send(self, to: str, content: EmailContent) -> None:
        self.sent.append((to, content))


@dataclass
class Outbox(TaskQueue):
    """Stands in for the job queue and the worker.

    Real jobs are committed on another connection, where they could not see a test's data
    and would outlive it. `deliver` runs the jobs here instead.
    """

    session_factory: SessionFactory
    mailer: FakeMailer = field(default_factory=FakeMailer)
    # `Any`: tasks with different argument models share one list.
    jobs: list[tuple[TaskDefinition[Any], dict[str, Any]]] = field(default_factory=list)

    async def defer[A: TaskArgs](self, task: TaskDefinition[A], args: A) -> int:
        self.jobs.append((task, args.model_dump(mode="json")))
        return len(self.jobs)

    async def deliver(self, storage: Storage | None = None) -> list[tuple[str, EmailContent]]:
        """Run the queued jobs, with storage if given, and return the emails they sent."""
        jobs, self.jobs = self.jobs, []
        self.mailer.sent = []
        resources = TaskResources(
            self.session_factory,
            self.mailer,
            APP_ORIGIN,
            TEST_KEY_RING,
            no_storage if storage is None else using(storage),
        )
        for task, args in jobs:
            await task.run(args, resources, attempts=0)
        return self.mailer.sent


def token_in(content: EmailContent) -> str:
    """Return the token from an email's link."""
    return content.button_url.partition("#token=")[2]
