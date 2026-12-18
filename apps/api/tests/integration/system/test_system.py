import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from tests.support import APP_ORIGIN, PRODUCTION_MAIL, ReadLogs, make_settings, swapped_state

from spendnice.app_factory import create_app
from spendnice.core import limits
from spendnice.core.db import Database


async def test_health_and_readiness(client: AsyncClient) -> None:
    for path in ("/api/v1/health", "/api/v1/health/ready"):
        response = await client.get(path)
        assert (response.status_code, response.json()) == (200, {"status": "ok"})


async def test_not_ready_when_the_database_is_unreachable(
    client: AsyncClient, running_app: FastAPI
) -> None:
    dead = Database(str(make_settings().database_url))
    with swapped_state(running_app, "database", dead):
        response = await client.get("/api/v1/health/ready")
    await dead.close()
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "EXTERNAL_SERVICE"


async def test_config_publishes_the_limits(client: AsyncClient) -> None:
    response = await client.get("/api/v1/config")
    assert response.status_code == 200
    assert response.json() == {
        "max_statement_bytes": limits.MAX_STATEMENT_BYTES,
        "max_attachment_bytes": limits.MAX_ATTACHMENT_BYTES,
        "max_profile_photo_bytes": limits.MAX_PROFILE_PHOTO_BYTES,
        "max_transaction_paise": 1_000_000_000,
        "earliest_transaction_date": "2026-09-01",
        "google_sign_in": False,
    }


@pytest.mark.parametrize(("env", "status"), [("production", 404), ("staging", 200)])
async def test_api_docs_are_off_in_production(env: str, status: int) -> None:
    transport = ASGITransport(create_app(make_settings(env=env, **PRODUCTION_MAIL)))
    async with AsyncClient(transport=transport, base_url=APP_ORIGIN) as client:
        assert (await client.get("/api/v1/openapi.json")).status_code == status
        assert (await client.get("/api/v1/docs")).status_code == status


async def test_access_log_shows_the_full_route_template(
    client: AsyncClient, log_lines: ReadLogs
) -> None:
    await client.get("/api/v1/health?token=leak")
    (line,) = log_lines()
    assert line["path"] == "/api/v1/health"
    assert "leak" not in str(line)
