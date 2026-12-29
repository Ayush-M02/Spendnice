"""Signing in, staying signed in and signing out, through the API."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
import time_machine
from httpx import AsyncClient, Response
from sqlalchemy import delete, select, text, update
from sqlalchemy.exc import DBAPIError
from tests.support import ReadLogs

from spendnice.core.audit import AuditEvent, purge_old_audit_events
from spendnice.core.db import SessionFactory
from spendnice.core.security import hash_token
from spendnice.modules.auth import purge_dead_rows
from spendnice.modules.auth.cookie import SESSION_COOKIE
from spendnice.modules.auth.models import SignInAttempts, User, UserSession
from spendnice.modules.auth.service import Purged

EMAIL = "ananya@example.com"
PASSWORD = "a short sentence"
START = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
async def account(client: AsyncClient, session_factory: SessionFactory) -> None:
    with time_machine.travel(START - timedelta(days=1), tick=False):
        await sign_up(client, EMAIL, "Ananya Iyer")
    # These tests start with nobody signed in.
    async with session_factory() as session, session.begin():
        await session.execute(delete(UserSession))


async def sign_up(client: AsyncClient, email: str, name: str) -> None:
    form = {"full_name": name, "email": email, "password": PASSWORD}
    assert (await client.post("/api/v1/auth/sign-up", json=form)).status_code == 204
    client.cookies.clear()


async def sign_in(client: AsyncClient, **changes: object) -> Response:
    body = {"email": EMAIL, "password": PASSWORD} | changes
    return await client.post("/api/v1/auth/sign-in", json=body)


async def me(client: AsyncClient) -> Response:
    return await client.get("/api/v1/auth/me")


async def test_signs_in_with_a_protected_cookie(
    client: AsyncClient, session_factory: SessionFactory
) -> None:
    response = await sign_in(client, email="ANANYA@example.com")
    assert response.status_code == 204
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{SESSION_COOKIE}=")
    parts = {part.strip().lower() for part in cookie.split(";")[1:]}
    assert {"httponly", "secure", "samesite=lax", "path=/", "max-age=2592000"} <= parts

    body = (await me(client)).json()
    uuid.UUID(body.pop("id"))
    assert body == {
        "full_name": "Ananya Iyer",
        "email": EMAIL,
        "pending_email": None,
        "password_changed_on": "2026-11-30",
        "theme": "system",
        "photo_url": None,
    }
    async with session_factory() as session:
        stored = (await session.scalars(select(UserSession.token_hash))).one()
    assert stored == hash_token(client.cookies[SESSION_COOKIE])


async def test_unticked_keep_me_signed_in_ends_with_the_browser_or_in_a_day(
    client: AsyncClient,
) -> None:
    with time_machine.travel(START, tick=False) as clock:
        response = await sign_in(client, keep_signed_in=False)
        assert "max-age" not in response.headers["set-cookie"].lower()
        clock.shift(timedelta(hours=23))
        assert (await me(client)).status_code == 200
        clock.shift(timedelta(hours=1))
        assert (await me(client)).status_code == 401


async def test_using_the_app_keeps_a_session_alive_for_at_most_30_days(client: AsyncClient) -> None:
    with time_machine.travel(START, tick=False) as clock:
        # The client drops its own cookie at Max-Age, so send it by hand.
        await sign_in(client)
        client.headers["Cookie"] = f"{SESSION_COOKIE}={client.cookies[SESSION_COOKIE]}"
        client.cookies.clear()
        for _ in range(4):
            clock.shift(timedelta(days=6))
            assert (await me(client)).status_code == 200
        clock.shift(timedelta(days=6))
        assert (await me(client)).status_code == 401


async def test_a_week_away_ends_a_session(client: AsyncClient) -> None:
    with time_machine.travel(START, tick=False) as clock:
        await sign_in(client)
        clock.shift(timedelta(days=7))
        assert (await me(client)).status_code == 401


async def test_changing_the_password_ends_older_sessions(
    client: AsyncClient, session_factory: SessionFactory
) -> None:
    await sign_in(client)
    async with session_factory() as session, session.begin():
        later = datetime.now(UTC) + timedelta(seconds=1)
        await session.execute(update(User).values(password_changed_at=later))
    assert (await me(client)).status_code == 401


@pytest.mark.parametrize("cookie", [None, "", "made-up", "x" * 5000])
async def test_refuses_a_missing_or_made_up_session(
    client: AsyncClient, cookie: str | None
) -> None:
    headers = {} if cookie is None else {"Cookie": f"{SESSION_COOKIE}={cookie}"}
    response = await client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


async def test_signing_in_again_replaces_the_old_session(client: AsyncClient) -> None:
    await sign_in(client)
    old = client.cookies[SESSION_COOKIE]
    await sign_in(client)
    assert client.cookies[SESSION_COOKIE] != old
    client.cookies.clear()
    response = await client.get("/api/v1/auth/me", headers={"Cookie": f"{SESSION_COOKIE}={old}"})
    assert response.status_code == 401


async def test_signing_out_ends_only_this_session_and_can_be_repeated(client: AsyncClient) -> None:
    await sign_in(client)
    phone = client.cookies[SESSION_COOKIE]
    client.cookies.clear()
    await sign_in(client)
    laptop = client.cookies[SESSION_COOKIE]

    for _ in range(2):
        response = await client.post("/api/v1/auth/sign-out")
        assert response.status_code == 204
        assert "max-age=0" in response.headers["set-cookie"].lower()
    assert SESSION_COOKIE not in client.cookies
    for token, status in ((laptop, 401), (phone, 200)):
        headers = {"Cookie": f"{SESSION_COOKIE}={token}"}
        assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == status


async def test_each_session_sees_only_its_own_user(client: AsyncClient) -> None:
    await sign_up(client, "ravi@example.com", "Ravi Kumar")
    await sign_in(client)
    assert (await me(client)).json()["full_name"] == "Ananya Iyer"
    client.cookies.clear()
    await sign_in(client, email="ravi@example.com")
    assert (await me(client)).json()["full_name"] == "Ravi Kumar"


def without_request_id(response: Response) -> tuple[int, dict[str, object]]:
    error = dict(response.json()["error"])
    error.pop("request_id")
    return response.status_code, error


async def test_unknown_emails_and_wrong_passwords_get_the_same_answer(client: AsyncClient) -> None:
    wrong = await sign_in(client, password="not the password")
    unknown = await sign_in(client, email="nobody@example.com")
    assert without_request_id(wrong) == without_request_id(unknown)
    status, error = without_request_id(wrong)
    assert (status, error["code"]) == (401, "INVALID_CREDENTIALS")
    assert error["message"] == "Email or password is incorrect."


@pytest.mark.parametrize("email", [EMAIL, "nobody@example.com"])
async def test_ten_failures_lock_any_email_for_15_minutes(client: AsyncClient, email: str) -> None:
    statuses = []
    with time_machine.travel(START, tick=False) as clock:
        for _ in range(10):
            response = await sign_in(client, email=email, password="not the password")
            statuses.append(response.status_code)
            clock.shift(timedelta(minutes=10))  # slow enough to pass the rate limits
        assert statuses == [401] * 10
        # The lock began at the tenth failure, 10 minutes ago.
        locked = await sign_in(client, email=email)
        assert locked.status_code == 429
        assert locked.headers["retry-after"] == "300"
        assert locked.json()["error"]["code"] == "RATE_LIMITED"
        clock.shift(timedelta(minutes=5))
        unlocked = await sign_in(client, email=email)
        assert unlocked.status_code == (204 if email == EMAIL else 401)


async def test_signing_in_forgets_earlier_failures(
    client: AsyncClient, session_factory: SessionFactory
) -> None:
    await sign_in(client, password="not the password")
    async with session_factory() as session:
        key = (await session.scalars(select(SignInAttempts.email_hash))).one()
    assert "ananya" not in key
    await sign_in(client)
    async with session_factory() as session:
        assert (await session.scalars(select(SignInAttempts))).all() == []


async def test_limits_attempts_per_email_and_per_address(client: AsyncClient) -> None:
    statuses = [(await sign_in(client)).status_code for _ in range(6)]
    assert statuses == [204] * 5 + [429]
    others = [(await sign_in(client, email=f"user{n}@example.com")).status_code for n in range(15)]
    assert others == [401] * 14 + [429]


async def test_logs_and_audit_never_hold_personal_data(
    client: AsyncClient, session_factory: SessionFactory, log_lines: ReadLogs
) -> None:
    log_lines()
    await sign_in(client, password="not the password")
    await sign_in(client)
    token = client.cookies[SESSION_COOKIE]
    user_id = (await me(client)).json()["id"]
    await client.post("/api/v1/auth/sign-out")

    lines = log_lines()
    for secret in (EMAIL, "Ananya", PASSWORD, "not the password", token, hash_token(token)):
        assert secret not in str(lines)
    finished = [line for line in lines if line["event"] == "request.completed"]
    assert finished[2]["path"] == "/api/v1/auth/me"
    async with session_factory() as session:
        rows = (await session.scalars(select(AuditEvent).order_by(AuditEvent.created_at))).all()
    events = {row.event for row in rows}
    assert events == {"auth.sign_up", "auth.sign_in_failed", "auth.sign_in", "auth.sign_out"}
    assert {str(row.user_id) for row in rows} == {user_id}
    assert all(len(row.ip_hash) == 64 for row in rows)


async def test_audit_events_cannot_be_changed_and_outlive_the_user(
    client: AsyncClient, session_factory: SessionFactory
) -> None:
    async with session_factory() as session:
        with pytest.raises(DBAPIError, match="append-only"):
            await session.execute(update(AuditEvent).values(event="nothing.happened"))
        await session.rollback()
    async with session_factory() as session, session.begin():
        await session.execute(text("DELETE FROM users"))
        assert (await session.scalars(select(AuditEvent.event))).all() == ["auth.sign_up"]


async def test_purges_delete_only_what_has_expired(
    client: AsyncClient, session_factory: SessionFactory
) -> None:
    with time_machine.travel(START, tick=False):
        await sign_in(client, password="not the password")
        await sign_in(client, email="nobody@example.com")
        client.cookies.clear()
        await sign_in(client)
    day, week = timedelta(days=1), timedelta(days=7)
    assert await purge_dead_rows(session_factory, now=START + day - timedelta(seconds=1)) == Purged(
        0, 0, 0
    )
    assert await purge_dead_rows(session_factory, now=START + day) == Purged(0, 1, 0)
    assert await purge_dead_rows(session_factory, now=START + week) == Purged(1, 0, 0)

    now = datetime.now(UTC)
    assert await purge_old_audit_events(session_factory, now=now) == 0
    assert await purge_old_audit_events(session_factory, now=now + timedelta(days=366)) > 0
