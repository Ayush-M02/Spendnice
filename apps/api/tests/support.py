"""Helpers for fixtures and tests that need a database or settings of their own."""

import asyncio
import os
import subprocess
import sys
from base64 import b64encode
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import asyncpg
from fastapi import FastAPI
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource
from testcontainers.community.postgres import PostgresContainer

from spendnice.core.config import Settings

API_ROOT = Path(__file__).parents[1]
INIT_SQL = API_ROOT.parents[1] / "docker" / "postgres" / "init.sql"
POSTGRES_IMAGE = "postgres:18.7"
# The official MinIO images were withdrawn. Same digest as docker-compose.yml.
MINIO_IMAGE = (
    "cgr.dev/chainguard/minio@sha256:"
    "8f5871e8b468f4495c6c25abd7823e8b41dd8e74eb3c6befc0447a22bcb24ad5"
)
APP_ORIGIN = "http://localhost:8080"
BREACHED_PASSWORD = "known to attackers"

type ReadLogs = Callable[[], list[dict[str, object]]]


def random_key() -> str:
    return b64encode(os.urandom(32)).decode()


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
        "app_encryption_keys": {"k1": random_key()},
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
        env={**os.environ, "DATABASE_MIGRATION_URL": urls.owner},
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
