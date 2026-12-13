"""Middleware and error handlers, on an app with routes that fail in every way."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import AfterValidator, BaseModel, ConfigDict
from sqlalchemy import insert
from tests.support import APP_ORIGIN, ReadLogs, make_settings

from spendnice.app_factory import create_app
from spendnice.core import errors
from spendnice.core.db import DbSession, SessionFactory
from spendnice.core.limits import MAX_BODY_BYTES
from spendnice.core.rate_limit import Limit, RateLimit, RateLimiter, RateLimitWindow, by_ip

BOOM = {
    "not-found": errors.NotFoundError("no such row", meta={"row_id": 7}),
    "validation": errors.ValidationError("bad", field_errors={"date": "Pick a date."}),
    "unauthorized": errors.UnauthorizedError("no session"),
    "external": errors.ExternalServiceError("storage exploded"),
    "crash": RuntimeError("secret detail"),
}


def _positive(value: int) -> int:
    if value <= 0:
        raise ValueError("Amount must be more than ₹0.")
    return value


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Annotated[int, AfterValidator(_positive)]


@pytest.fixture
async def broken(session_factory: SessionFactory) -> AsyncIterator[AsyncClient]:
    app: FastAPI = create_app(make_settings())
    app.state.session_factory = session_factory
    app.state.rate_limiter = RateLimiter(session_factory, b"key")

    @app.get("/boom/{kind}")
    async def boom(kind: str) -> None:
        raise BOOM[kind]

    @app.post("/body")
    async def body(body: Body) -> Body:
        return body

    @app.post("/duplicate")
    async def duplicate(session: DbSession) -> None:
        row = {"key": "leak", "window_start": datetime(2026, 12, 1, tzinfo=UTC), "count": 1}
        async with session.begin():
            await session.execute(insert(RateLimitWindow).values(row))
            await session.execute(insert(RateLimitWindow).values(row))

    @app.get("/limited", dependencies=[Depends(RateLimit(Limit("t", 2, 3600), by=by_ip))])
    async def limited() -> None:
        return None

    async with AsyncClient(
        transport=ASGITransport(app), base_url=APP_ORIGIN, headers={"Origin": APP_ORIGIN}
    ) as client:
        yield client


@pytest.mark.parametrize(
    ("kind", "status", "code", "level"),
    [
        ("not-found", 404, "NOT_FOUND", "info"),
        ("validation", 422, "VALIDATION_FAILED", "info"),
        ("unauthorized", 401, "UNAUTHENTICATED", "warning"),
        ("external", 502, "EXTERNAL_SERVICE", "error"),
        ("crash", 500, "INTERNAL", "error"),
    ],
)
async def test_errors_become_the_envelope_and_are_logged_once(
    broken: AsyncClient, log_lines: ReadLogs, kind: str, status: int, code: str, level: str
) -> None:
    response = await broken.get(f"/boom/{kind}", headers={"x-request-id": "abcd-1234"})
    error = response.json()["error"]
    assert (response.status_code, error["code"], error["request_id"]) == (status, code, "abcd-1234")
    assert response.headers["x-request-id"] == "abcd-1234"
    assert response.headers["cache-control"] == "private, no-store"
    for detail in ("secret detail", "exploded", "no such row"):
        assert detail not in response.text

    handled, access = log_lines()
    assert (handled["level"], handled["request_id"]) == (level, "abcd-1234")
    assert ("exception" in handled) == (level == "error")
    assert access["event"] == "request.completed"
    assert (access["path"], access["status"]) == ("/boom/{kind}", status)


async def test_field_errors_reach_the_form(broken: AsyncClient) -> None:
    ours = await broken.get("/boom/validation")
    assert ours.json()["error"]["field_errors"] == {"date": "Pick a date."}

    response = await broken.post("/body", json={"amount": 0, "user_id": "someone-else"})
    assert response.status_code == 422
    assert response.json()["error"]["field_errors"] == {
        "amount": "Amount must be more than ₹0.",
        "user_id": "This field isn't allowed.",
    }
    missing = await broken.post("/body", json={})
    assert missing.json()["error"]["field_errors"] == {"amount": "This field is required."}


async def test_unknown_routes_use_the_envelope_and_hide_the_path(
    broken: AsyncClient, log_lines: ReadLogs
) -> None:
    response = await broken.get("/nope/leak")
    assert (response.status_code, response.json()["error"]["code"]) == (404, "NOT_FOUND")
    assert (await broken.delete("/body")).status_code == 405
    lines = log_lines()
    assert "leak" not in str(lines)
    assert "unmatched" in [line.get("path") for line in lines]


async def test_untranslated_integrity_errors_are_conflicts_without_data_in_logs(
    broken: AsyncClient, log_lines: ReadLogs
) -> None:
    response = await broken.post("/duplicate")
    assert (response.status_code, response.json()["error"]["code"]) == (409, "CONFLICT")
    lines = log_lines()
    assert lines[0]["constraint"] == "pk_rate_limits"
    assert "leak" not in str(lines)


async def test_replaces_request_ids_that_could_forge_log_lines(broken: AsyncClient) -> None:
    response = await broken.get("/limited", headers={"x-request-id": "bad id {}"})
    assert len(response.headers["x-request-id"]) == 36


@pytest.mark.parametrize(
    ("headers", "allowed"),
    [
        ({"Origin": APP_ORIGIN}, True),
        ({"Sec-Fetch-Site": "same-origin"}, True),
        ({"Origin": "https://evil.example"}, False),
        ({"Origin": "null"}, False),
        ({"Origin": "https://evil.example", "Sec-Fetch-Site": "same-origin"}, False),
        ({"Sec-Fetch-Site": "cross-site"}, False),
        ({"Sec-Fetch-Site": "same-site"}, False),
        ({}, False),
    ],
)
async def test_writes_must_come_from_our_own_origin(
    broken: AsyncClient, headers: dict[str, str], allowed: bool
) -> None:
    del broken.headers["Origin"]
    response = await broken.post("/body", json={"amount": 1}, headers=headers)
    assert response.status_code == (200 if allowed else 403)
    # Reads are never blocked: they must not change anything.
    read = await broken.get("/boom/not-found", headers=headers)
    assert read.status_code == 404


async def test_refuses_oversized_bodies_declared_or_streamed(broken: AsyncClient) -> None:
    async def chunks() -> AsyncIterator[bytes]:
        for _ in range(MAX_BODY_BYTES // 65536 + 2):
            yield b" " * 65536

    json_type = {"Content-Type": "application/json"}
    declared = await broken.post("/body", content=b" " * (MAX_BODY_BYTES + 1), headers=json_type)
    streamed = await broken.post("/body", content=chunks(), headers=json_type)
    for response in (declared, streamed):
        assert response.status_code == 413
        assert response.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


async def test_rate_limited_route_says_when_to_retry(broken: AsyncClient) -> None:
    assert [(await broken.get("/limited")).status_code for _ in range(3)] == [200, 200, 429]
    response = await broken.get("/limited")
    assert 0 < int(response.headers["retry-after"]) <= 2 * 3600
