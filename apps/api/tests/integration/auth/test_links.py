"""Resetting or changing a password, through the API."""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import pytest
import time_machine
from httpx import AsyncClient, Response
from sqlalchemy import delete, select
from tests.support import APP_ORIGIN, BREACHED_PASSWORD, Outbox, ReadLogs, token_in

from spendnice.core import rate_limit
from spendnice.core.audit import AuditEvent
from spendnice.core.db import Database, SessionFactory
from spendnice.core.errors import LinkExpiredError
from spendnice.core.security import hash_token
from spendnice.modules.auth import link_service, purge_dead_rows, repository
from spendnice.modules.auth.cookie import SESSION_COOKIE
from spendnice.modules.auth.models import AuthToken, TokenPurpose, User

EMAIL = "ananya@example.com"
OTHER = "ravi@example.com"
PASSWORD = "a short sentence"
NEW_PASSWORD = "quite another sentence"
START = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


async def post(client: AsyncClient, path: str, **body: object) -> Response:
    return await client.post(f"/api/v1/auth/{path}", json=body)


async def sign_in(client: AsyncClient, email: str = EMAIL, password: str = PASSWORD) -> Response:
    return await post(client, "sign-in", email=email, password=password)


async def me(client: AsyncClient, token: str | None = None) -> Response:
    headers = {"Cookie": f"{SESSION_COOKIE}={token}"} if token else {}
    return await client.get("/api/v1/auth/me", headers=headers)


async def is_verified(session_factory: SessionFactory, email: str = EMAIL) -> bool:
    async with session_factory() as session:
        return (
            await session.scalar(select(User.email_verified_at).where(User.email == email))
        ) is not None


async def sign_up(client: AsyncClient, email: str, name: str) -> None:
    """Create an account, leaving `client` signed out."""
    response = await post(client, "sign-up", full_name=name, email=email, password=PASSWORD)
    assert response.status_code == 204
    client.cookies.clear()


@pytest.fixture
async def account(client: AsyncClient) -> None:
    await sign_up(client, EMAIL, "Ananya Iyer")


async def ask_for_reset(client: AsyncClient, outbox: Outbox, email: str = EMAIL) -> str:
    assert (await post(client, "forgot-password", email=email)).status_code == 202
    ((to, content),) = await outbox.deliver()
    assert to == email
    assert content.button_url.startswith(f"{APP_ORIGIN}/reset-password#token=")
    return token_in(content)


def assert_expired(response: Response) -> None:
    assert response.status_code == 410
    assert response.json()["error"]["code"] == "LINK_EXPIRED"


async def test_links_expire(client: AsyncClient, outbox: Outbox) -> None:
    with time_machine.travel(START, tick=False) as clock:
        await sign_up(client, EMAIL, "Ananya Iyer")
        reset = await ask_for_reset(client, outbox)
        clock.shift(timedelta(hours=1))
        assert_expired(await post(client, "reset-password", token=reset, password=NEW_PASSWORD))


async def test_unknown_emails_get_the_same_answer_and_no_email(
    client: AsyncClient, outbox: Outbox, account: None
) -> None:
    path = "forgot-password"
    known = await post(client, path, email=EMAIL)
    unknown = await post(client, path, email="nobody@example.com")
    assert (known.status_code, known.content) == (unknown.status_code, unknown.content)
    # Both queue one job, so neither takes longer.
    assert len(outbox.jobs) == 2
    assert [to for to, _ in await outbox.deliver()] == [EMAIL]


async def test_reset_changes_the_password_and_signs_out_everywhere(
    client: AsyncClient, outbox: Outbox, session_factory: SessionFactory, account: None
) -> None:
    await sign_up(client, OTHER, "Ravi Kumar")
    await sign_in(client, OTHER)
    others_session = client.cookies[SESSION_COOKIE]
    client.cookies.clear()
    await sign_in(client)
    session = client.cookies[SESSION_COOKIE]
    unused = await ask_for_reset(client, outbox)
    token = await ask_for_reset(client, outbox)

    response = await post(client, "reset-password", token=token, password=NEW_PASSWORD)
    assert response.status_code == 204
    assert "max-age=0" in response.headers["set-cookie"].lower()
    ((to, content),) = await outbox.deliver()
    assert (to, content.subject) == (EMAIL, "Your Spendnice password was changed")

    assert (await me(client, session)).status_code == 401
    assert (await me(client, others_session)).status_code == 200
    # The link showed they can read the email, and every older link stopped working.
    assert await is_verified(session_factory)
    for used in (token, unused):
        assert_expired(await post(client, "reset-password", token=used, password=NEW_PASSWORD))
    assert (await sign_in(client)).status_code == 401
    assert (await sign_in(client, password=NEW_PASSWORD)).status_code == 204


async def test_reset_lifts_a_lock_and_the_limit_on_attempts(
    client: AsyncClient, outbox: Outbox, account: None
) -> None:
    with time_machine.travel(datetime.now(UTC), tick=False) as clock:
        for _ in range(9):
            await sign_in(client, password="not the password")
            clock.shift(timedelta(minutes=10))
        # The tenth failure locks, and the rest use up the limit for this email.
        statuses = [
            (await sign_in(client, password="not the password")).status_code for _ in range(6)
        ]
        assert statuses[0] == 401
        assert set(statuses[1:]) == {429}
        token = await ask_for_reset(client, outbox)
        await post(client, "reset-password", token=token, password=NEW_PASSWORD)
        assert (await sign_in(client, password=NEW_PASSWORD)).status_code == 204


async def test_a_refused_password_does_not_use_up_the_link(
    client: AsyncClient, outbox: Outbox, account: None
) -> None:
    token = await ask_for_reset(client, outbox)
    for password, message in (
        (BREACHED_PASSWORD, "This password has appeared in a data breach. Choose a different one."),
        ("too short", "Use at least 12 characters."),
    ):
        response = await post(client, "reset-password", token=token, password=password)
        assert response.status_code == 422
        assert response.json()["error"]["field_errors"] == {"password": message}
    response = await post(client, "reset-password", token=token, password=NEW_PASSWORD)
    assert response.status_code == 204


async def test_changing_the_password_keeps_only_this_session(
    client: AsyncClient, outbox: Outbox, account: None
) -> None:
    await sign_up(client, OTHER, "Ravi Kumar")
    others_reset = await ask_for_reset(client, outbox, OTHER)
    await sign_in(client, OTHER)
    others_session = client.cookies[SESSION_COOKIE]
    client.cookies.clear()
    await sign_in(client)
    phone = client.cookies[SESSION_COOKIE]
    client.cookies.clear()
    await sign_in(client)
    laptop = client.cookies[SESSION_COOKIE]
    reset = await ask_for_reset(client, outbox)

    response = await post(
        client, "change-password", current_password=PASSWORD, new_password=NEW_PASSWORD
    )
    assert response.status_code == 204
    assert "max-age=2591" in response.headers["set-cookie"].lower()  # just under 30 days
    assert (await me(client)).status_code == 200
    for old in (phone, laptop):
        assert (await me(client, old)).status_code == 401
    assert_expired(await post(client, "reset-password", token=reset, password=NEW_PASSWORD))
    assert (await me(client, others_session)).status_code == 200
    ((to, content),) = await outbox.deliver()
    assert (to, content.subject) == (EMAIL, "Your Spendnice password was changed")
    response = await post(client, "reset-password", token=others_reset, password=NEW_PASSWORD)
    assert response.status_code == 204


async def test_changing_the_password_does_not_extend_the_session(
    client: AsyncClient, account: None
) -> None:
    with time_machine.travel(datetime.now(UTC), tick=False) as clock:
        await post(client, "sign-in", email=EMAIL, password=PASSWORD, keep_signed_in=False)
        clock.shift(timedelta(hours=20))
        response = await post(
            client, "change-password", current_password=PASSWORD, new_password=NEW_PASSWORD
        )
        assert response.status_code == 204
        assert "max-age" not in response.headers["set-cookie"].lower()
        assert (await me(client)).status_code == 200
        clock.shift(timedelta(hours=4))
        assert (await me(client)).status_code == 401


async def test_changing_the_password_needs_the_current_one(
    client: AsyncClient, account: None
) -> None:
    body = {"current_password": "not the password", "new_password": NEW_PASSWORD}
    assert (await post(client, "change-password", **body)).status_code == 401
    await sign_in(client)
    response = await post(client, "change-password", **body)
    assert response.status_code == 422
    assert response.json()["error"]["field_errors"] == {
        "current_password": "That isn't your current password."
    }
    response = await post(
        client, "change-password", current_password=PASSWORD, new_password=BREACHED_PASSWORD
    )
    assert response.json()["error"]["field_errors"].keys() == {"new_password"}
    statuses = [(await post(client, "change-password", **body)).status_code for _ in range(4)]
    assert statuses == [422, 422, 422, 429]
    assert (await me(client)).status_code == 200


async def test_limits_emails_per_address_and_per_caller(client: AsyncClient) -> None:
    path = "forgot-password"
    statuses = [(await post(client, path, email=EMAIL)).status_code for _ in range(4)]
    assert statuses == [202, 202, 202, 429]
    others = [
        (await post(client, path, email=f"user{n}@example.com")).status_code for n in range(8)
    ]
    assert others[:6] == [202] * 6
    assert others[-1] == 429


async def test_limits_guesses_at_links(client: AsyncClient) -> None:
    body = {"token": "made-up", "password": NEW_PASSWORD}
    statuses = [(await post(client, "reset-password", **body)).status_code for _ in range(21)]
    assert statuses == [410] * 20 + [429]


async def test_tokens_exist_only_in_the_email(
    client: AsyncClient, outbox: Outbox, session_factory: SessionFactory, log_lines: ReadLogs
) -> None:
    log_lines()
    await post(client, "sign-up", full_name="Ananya Iyer", email=EMAIL, password=PASSWORD)
    await post(client, "forgot-password", email=EMAIL)
    assert EMAIL not in str(outbox.jobs)
    ((_, reset),) = await outbox.deliver()
    tokens = [token_in(reset)]
    await post(client, "reset-password", token=tokens[0], password=NEW_PASSWORD)

    async with session_factory() as session:
        stored = set((await session.scalars(select(AuthToken.token_hash))).all())
        events = set((await session.scalars(select(AuditEvent.event))).all())
    assert stored == {hash_token(token) for token in tokens}
    assert events == {
        "auth.sign_up",
        "auth.password_reset_requested",
        "auth.password_reset",
    }
    lines = str(log_lines())
    for secret in (*tokens, *stored, EMAIL, "Ananya", PASSWORD, NEW_PASSWORD):
        assert secret not in lines


async def test_purge_deletes_links_a_week_after_they_expire(
    client: AsyncClient, outbox: Outbox, session_factory: SessionFactory
) -> None:
    with time_machine.travel(START, tick=False):
        await sign_up(client, EMAIL, "Ananya Iyer")
        await ask_for_reset(client, outbox)
    gone_at = START + timedelta(days=7, hours=1)
    assert (await purge_dead_rows(session_factory, now=gone_at - timedelta(seconds=1))).links == 0
    assert (await purge_dead_rows(session_factory, now=gone_at)).links == 1


async def test_a_link_used_twice_at_once_works_once(database: Database) -> None:
    # Real connections: a shared test transaction would hide the race.
    email, token = f"{uuid.uuid4()}@example.com", str(uuid.uuid4())
    now = datetime.now(UTC)
    async with database.session_factory() as session, session.begin():
        user_id = await repository.insert_user(session, email=email, password_hash="x", now=now)
        assert user_id is not None
        repository.add_token(
            session,
            user_id,
            purpose=TokenPurpose.RESET_PASSWORD,
            token_hash=hash_token(token),
            expires_at=now + timedelta(hours=1),
        )

    async def attempt() -> bool:
        async with database.session_factory() as session:
            try:
                async with session.begin():
                    await link_service.use_link(session, token, TokenPurpose.RESET_PASSWORD)
            except LinkExpiredError:
                return False
            return True

    assert sorted(await asyncio.gather(*(attempt() for _ in range(5)))) == [False] * 4 + [True]
    async with database.session_factory() as session, session.begin():
        await session.execute(delete(User).where(User.email == email))
        await session.execute(delete(AuditEvent).where(AuditEvent.ip_hash == email))


async def test_a_reset_unlinks_google(
    client: AsyncClient, outbox: Outbox, session_factory: SessionFactory, account: None
) -> None:
    async with session_factory() as session, session.begin():
        (await session.scalars(select(User))).one().google_sub = "google-1"
    token = await ask_for_reset(client, outbox)
    await post(client, "reset-password", token=token, password=NEW_PASSWORD)
    async with session_factory() as session:
        assert (await session.scalars(select(User.google_sub))).one() is None


async def test_changing_the_password_unlinks_google(
    client: AsyncClient, session_factory: SessionFactory, account: None
) -> None:
    await sign_in(client)
    async with session_factory() as session, session.begin():
        (await session.scalars(select(User))).one().google_sub = "google-1"
    response = await post(
        client, "change-password", current_password=PASSWORD, new_password=NEW_PASSWORD
    )
    assert response.status_code == 204
    async with session_factory() as session:
        assert (await session.scalars(select(User.google_sub))).one() is None


async def test_one_address_gets_at_most_three_reset_emails_an_hour(
    client: AsyncClient, outbox: Outbox, account: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    network = ""
    monkeypatch.setattr(rate_limit, "client_network", lambda _host: network)
    for n in range(5):
        network = f"network-{n}"
        # The same answer every time, so nothing is learned and nobody is turned away.
        assert (await post(client, "forgot-password", email=EMAIL)).status_code == 202
    assert [to for to, _ in await outbox.deliver()] == [EMAIL] * 3


async def test_guesses_from_many_networks_share_one_ceiling(
    client: AsyncClient, account: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    network = ""
    monkeypatch.setattr(rate_limit, "client_network", lambda _host: network)
    statuses = []
    for n in range(31):
        network = f"network-{n // 3}"
        statuses.append((await sign_in(client, password="not the password")).status_code)
    assert statuses == [401] * 30 + [429]
