"""Live sync: who may connect, who hears what, and when a socket ends.

The writes of `client` are rolled back, so Postgres never delivers their signals. Tests that
need one delivered commit it through `database`, which leaves nothing behind.
"""

import asyncio
import uuid
from collections.abc import Awaitable, Callable, Iterator
from contextlib import AbstractAsyncContextManager, ExitStack
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from sqlalchemy import event, select, text, update
from tests.images import image_bytes
from tests.support import APP_ORIGIN, Outbox, ReadLogs, SignInAs, token_in
from tests.websocket import HandshakeRefusedError, Socket, connected

from spendnice.core.db import Database, SessionFactory
from spendnice.core.limits import MAX_LIVE_MESSAGE_CHARS, MAX_LIVE_SOCKETS_PER_USER
from spendnice.core.live_sync import notify_user_changed
from spendnice.modules.auth.cookie import SESSION_COOKIE
from spendnice.modules.auth.models import UserSession
from spendnice.modules.live import service
from spendnice.modules.live.listener import APPLICATION_NAME
from spendnice.modules.live.router import HANDSHAKES_PER_USER

type Connect = Callable[..., AbstractAsyncContextManager[Socket]]
type Signal = Callable[[uuid.UUID], Awaitable[None]]


@pytest.fixture(autouse=True)
async def listening(running_app: FastAPI) -> None:
    await wait_until_listening(running_app, True)


async def wait_until_listening(app: FastAPI, expected: bool) -> None:
    async with asyncio.timeout(10):
        # Polled: production code has no use for an event here.
        while app.state.live_hub.is_listening is not expected:  # noqa: ASYNC110
            await asyncio.sleep(0.02)


@pytest.fixture
async def ananya(client: AsyncClient, sign_in_as: SignInAs) -> uuid.UUID:
    await sign_in_as("Ananya Iyer")
    return await my_id(client)


async def my_id(client: AsyncClient) -> uuid.UUID:
    return uuid.UUID((await client.get("/api/v1/auth/me")).json()["id"])


@pytest.fixture
def connect(running_app: FastAPI, client: AsyncClient) -> Connect:
    """Open a socket with the cookie `client` holds now."""

    def open_socket(**headers: str) -> AbstractAsyncContextManager[Socket]:
        cookie = f"{SESSION_COOKIE}={client.cookies.get(SESSION_COOKIE)}"
        sent = {"Origin": APP_ORIGIN, "Cookie": cookie} | headers
        return connected(running_app, "/api/v1/live", sent)

    return open_socket


@pytest.fixture
def signal(database: Database) -> Signal:
    """Commit a signal, as a write in another process would."""

    async def commit(user_id: uuid.UUID) -> None:
        async with database.session_factory() as session, session.begin():
            await notify_user_changed(session, user_id)

    return commit


async def test_hears_at_once_and_after_each_change(
    ananya: uuid.UUID, connect: Connect, signal: Signal
) -> None:
    # One socket: the test's single connection cannot check two sessions at once. Several are
    # covered by tests/unit/live and e2e/tests/live-sync.spec.ts.
    async with connect() as socket:
        # On connecting, for whatever changed since the page was loaded.
        assert await socket.receive() == "changed"
        await signal(ananya)
        assert await socket.receive() == "changed"


async def test_another_user_and_a_rolled_back_write_are_not_heard(
    client: AsyncClient,
    sign_in_as: SignInAs,
    ananya: uuid.UUID,
    connect: Connect,
    signal: Signal,
    database: Database,
) -> None:
    async with connect() as hers:
        await hers.receive()
        await sign_in_as("Rohan Mehta")
        async with connect() as his:
            await his.receive()
            async with database.session_factory() as session:
                await notify_user_changed(session, ananya)
                await session.rollback()
            # Postgres keeps the order, so once Rohan hears, Ananya would have heard too.
            await signal(await my_id(client))
            assert await his.receive() == "changed"
            assert not hers.has_unread


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({"Origin": "https://evil.example"}, 403),
        ({"Origin": ""}, 403),
        ({"Cookie": "other=1"}, 401),
        ({"Cookie": f"{SESSION_COOKIE}=made-up"}, 401),
    ],
)
async def test_refuses_other_sites_and_people_without_a_session(
    ananya: uuid.UUID, connect: Connect, headers: dict[str, str], status: int
) -> None:
    with pytest.raises(HandshakeRefusedError) as refused:
        async with connect(**headers):
            pass
    assert refused.value.status == status


async def test_closes_when_the_session_is_signed_out(
    client: AsyncClient, ananya: uuid.UUID, connect: Connect, signal: Signal
) -> None:
    async with connect() as socket:
        await socket.receive()
        assert (await client.post("/api/v1/auth/sign-out")).status_code == 204
        await signal(ananya)
        await expect_close(socket, service.CloseCode.SESSION_ENDED)


async def test_closes_without_a_signal_when_the_session_expires(
    ananya: uuid.UUID,
    connect: Connect,
    session_factory: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(service, "LIVE_HEARTBEAT_SECONDS", 0.05)
    async with connect() as socket:
        assert await socket.receive() == "changed"
        assert await socket.receive() == "alive"
        async with session_factory() as session, session.begin():
            await session.execute(
                update(UserSession)
                .where(UserSession.user_id == ananya)
                .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
            )
        await expect_close(socket, service.CloseCode.SESSION_ENDED)


async def test_does_not_keep_the_session_alive(
    ananya: uuid.UUID, connect: Connect, session_factory: SessionFactory, signal: Signal
) -> None:
    seen = datetime.now(UTC) - timedelta(days=1)
    async with session_factory() as session, session.begin():
        await session.execute(
            update(UserSession).where(UserSession.user_id == ananya).values(last_seen_at=seen)
        )
    async with connect() as socket:
        await socket.receive()
        await signal(ananya)
        await socket.receive()
    async with session_factory() as session:
        stored = await session.scalar(
            select(UserSession.last_seen_at).where(UserSession.user_id == ananya)
        )
    assert stored == seen


async def test_a_lost_listener_drops_sockets_and_comes_back(
    running_app: FastAPI,
    ananya: uuid.UUID,
    connect: Connect,
    signal: Signal,
    database: Database,
) -> None:
    async with connect() as socket:
        await socket.receive()
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity"
                    " WHERE application_name = :name"
                ),
                {"name": APPLICATION_NAME},
            )
        await expect_close(socket, service.CloseCode.RECONNECT)
    # Signals would be missed until it listens again.
    with pytest.raises(HandshakeRefusedError):
        async with connect():
            pass
    await wait_until_listening(running_app, True)
    async with connect() as socket:
        await socket.receive()
        await signal(ananya)
        assert await socket.receive() == "changed"


async def test_ignores_what_clients_say_up_to_a_size(
    ananya: uuid.UUID, connect: Connect, signal: Signal
) -> None:
    async with connect() as socket:
        await socket.receive()
        socket.send("x" * MAX_LIVE_MESSAGE_CHARS)
        await signal(ananya)
        assert await socket.receive() == "changed"
        socket.send("x" * (MAX_LIVE_MESSAGE_CHARS + 1))
        await expect_close(socket, service.CloseCode.TOO_BIG)


async def test_limits_open_sockets_and_frees_their_places(
    running_app: FastAPI, ananya: uuid.UUID, connect: Connect
) -> None:
    hub = running_app.state.live_hub
    with ExitStack() as places:
        for _ in range(MAX_LIVE_SOCKETS_PER_USER):
            places.enter_context(hub.join(ananya))
        with pytest.raises(HandshakeRefusedError) as refused:
            async with connect():
                pass
        assert refused.value.status == 429
    async with connect() as socket:
        assert await socket.receive() == "changed"
    assert hub._sockets == {}


async def test_limits_handshakes(running_app: FastAPI, ananya: uuid.UUID, connect: Connect) -> None:
    async with connect() as socket:
        await socket.receive()
    # The handshake above was the first.
    for _ in range(HANDSHAKES_PER_USER.max_hits - 1):
        await running_app.state.rate_limiter.hit(HANDSHAKES_PER_USER, str(ananya))
    with pytest.raises(HandshakeRefusedError) as refused:
        async with connect():
            pass
    assert refused.value.status == 429


async def test_logs_who_but_not_the_cookie(
    client: AsyncClient, ananya: uuid.UUID, connect: Connect, log_lines: ReadLogs
) -> None:
    async with connect() as socket:
        await socket.receive()
    lines = log_lines()
    events = [line["event"] for line in lines]
    assert events == ["live.connected", "live.disconnected"]
    assert {line["user_id"] for line in lines} == {str(ananya)}
    assert client.cookies[SESSION_COOKIE] not in str(lines)


# --- Every write signals ---

PASSWORD = "a short sentence"
LUNCH = {
    "amount": "450.50",
    "category_id": "food",
    "date": "2026-12-01",
}


@pytest.fixture
def signalled(database: Database) -> Iterator[list[str]]:
    """The user ids signalled so far, whether or not the transaction commits."""
    seen: list[str] = []

    # `Any`: SQLAlchemy passes driver-specific objects to this hook.
    def watch(_c: Any, _cur: Any, sql: str, params: Any, _ctx: Any, _many: Any) -> None:
        if "pg_notify" in sql:
            seen.append(params[1])

    event.listen(database.engine.sync_engine, "before_cursor_execute", watch)
    yield seen
    event.remove(database.engine.sync_engine, "before_cursor_execute", watch)


@pytest.fixture
async def lunch(client: AsyncClient, ananya: uuid.UUID) -> str:
    created = await client.post("/api/v1/transactions", json=LUNCH)
    return f"/api/v1/transactions/{created.json()['id']}"


async def test_every_transaction_write_signals_once(
    client: AsyncClient, ananya: uuid.UUID, lunch: str, signalled: list[str]
) -> None:
    receipt = {"content": image_bytes(), "headers": {"Content-Type": "image/jpeg"}}
    steps: list[tuple[str, str, dict[str, Any], int]] = [
        ("POST", "/api/v1/transactions", {"json": LUNCH}, 1),
        ("PATCH", lunch, {"json": {"amount": "500"}}, 1),
        ("PATCH", lunch, {"json": {}}, 0),
        ("POST", f"{lunch}/attachment", receipt, 1),
        ("DELETE", f"{lunch}/attachment", {}, 1),
        ("DELETE", f"{lunch}/attachment", {}, 0),
        ("DELETE", lunch, {}, 1),
        ("DELETE", lunch, {}, 0),
        ("POST", f"{lunch}/restore", {}, 1),
        ("POST", f"{lunch}/restore", {}, 0),
        ("GET", "/api/v1/transactions", {}, 0),
    ]
    await expect_signals(client, ananya, steps, signalled)


async def test_every_account_write_signals_once(
    client: AsyncClient, ananya: uuid.UUID, signalled: list[str]
) -> None:
    photo = {"content": image_bytes(), "headers": {"Content-Type": "image/jpeg"}}
    change = {"current_password": PASSWORD, "new_password": "another short sentence"}
    move = {"current_password": PASSWORD, "new_email": "new@example.com"}
    steps: list[tuple[str, str, dict[str, Any], int]] = [
        ("PATCH", "/api/v1/profile", {"json": {"city": "Pune"}}, 1),
        ("PATCH", "/api/v1/profile", {"json": {}}, 0),
        ("PUT", "/api/v1/profile/photo", photo, 1),
        ("DELETE", "/api/v1/profile/photo", {}, 1),
        ("PATCH", "/api/v1/preferences", {"json": {"theme": "dark"}}, 1),
        ("POST", "/api/v1/auth/change-email", {"json": move}, 1),
        ("POST", "/api/v1/auth/change-password", {"json": change}, 1),
        ("POST", "/api/v1/auth/sign-out", {}, 1),
    ]
    await expect_signals(client, ananya, steps, signalled)


async def test_deleting_the_account_signals(
    client: AsyncClient, ananya: uuid.UUID, signalled: list[str]
) -> None:
    gone = {"current_password": PASSWORD, "confirmation": "DELETE"}
    steps: list[tuple[str, str, dict[str, Any], int]] = [
        ("DELETE", "/api/v1/auth/me", {"json": gone}, 1),
    ]
    await expect_signals(client, ananya, steps, signalled)


async def test_every_emergency_fund_write_signals_once(
    client: AsyncClient, ananya: uuid.UUID, signalled: list[str]
) -> None:
    fund = {
        "essentials": "25,000",
        "target_months": 6,
        "current_savings": "50,000",
        "monthly_contribution": "5,000",
    }
    steps: list[tuple[str, str, dict[str, Any], int]] = [
        ("PUT", "/api/v1/emergency-fund", {"json": fund}, 1),
        # Auto-save sends the same values again; other devices need not refresh.
        ("PUT", "/api/v1/emergency-fund", {"json": fund}, 0),
        ("PUT", "/api/v1/emergency-fund", {"json": fund | {"target_months": 9}}, 1),
        ("GET", "/api/v1/emergency-fund", {}, 0),
        ("GET", "/api/v1/emergency-fund/suggested-essentials", {}, 0),
    ]
    await expect_signals(client, ananya, steps, signalled)


async def test_every_budget_write_signals_once(
    client: AsyncClient, ananya: uuid.UUID, signalled: list[str]
) -> None:
    overall = {"amount": "40,000", "period": "monthly", "start_date": "2026-12-01"}
    food = "/api/v1/budgets/categories/food"
    steps: list[tuple[str, str, dict[str, Any], int]] = [
        ("PUT", "/api/v1/budgets/overall", {"json": overall}, 1),
        # The same values again change nothing; other devices need not refresh.
        ("PUT", "/api/v1/budgets/overall", {"json": overall}, 0),
        ("PUT", "/api/v1/budgets/overall", {"json": overall | {"period": "weekly"}}, 1),
        ("PUT", "/api/v1/budgets/category-period", {"json": {"period": "weekly"}}, 1),
        ("PUT", "/api/v1/budgets/category-period", {"json": {"period": "weekly"}}, 0),
        ("PUT", food, {"json": {"amount": "5,000"}}, 1),
        ("PUT", food, {"json": {"amount": "5,000"}}, 0),
        ("PUT", food, {"json": {"amount": "6,000"}}, 1),
        ("DELETE", food, {}, 1),
        ("GET", "/api/v1/budgets", {}, 0),
        ("GET", "/api/v1/budgets/vs-actual", {}, 0),
        ("GET", "/api/v1/alerts", {}, 0),
    ]
    await expect_signals(client, ananya, steps, signalled)


async def test_every_emailed_link_signals(
    client: AsyncClient, ananya: uuid.UUID, outbox: Outbox, signalled: list[str]
) -> None:
    async def use(ask: str, body: dict[str, str], finish: str, extra: dict[str, str]) -> None:
        assert (await client.post(f"/api/v1/auth/{ask}", json=body)).status_code == 202
        (_, content), *_ = reversed(await outbox.deliver())
        signalled.clear()
        sent = {"token": token_in(content)} | extra
        assert (await client.post(f"/api/v1/auth/{finish}", json=sent)).status_code == 204
        assert signalled == [str(ananya)], finish

    email = {"email": "ananya@example.com"}
    await use("resend-verification", email, "verify-email", {})
    move = {"current_password": PASSWORD, "new_email": "new@example.com"}
    await use("change-email", move, "confirm-email", {})
    await use(
        "forgot-password",
        {"email": "new@example.com"},
        "reset-password",
        {"password": "another short sentence"},
    )


async def test_signing_in_over_someone_elses_session_signals_them(
    client: AsyncClient, sign_in_as: SignInAs, ananya: uuid.UUID, signalled: list[str]
) -> None:
    signalled.clear()
    await sign_in_as("Rohan Mehta")
    assert signalled == [str(ananya)]


async def expect_signals(
    client: AsyncClient,
    user_id: uuid.UUID,
    steps: list[tuple[str, str, dict[str, Any], int]],
    signalled: list[str],
) -> None:
    signalled.clear()
    for method, path, body, expected in steps:
        response: Response = await client.request(method, path, **body)
        assert response.is_success, (method, path, response.text)
        assert signalled == [str(user_id)] * expected, (method, path)
        signalled.clear()


async def expect_close(socket: Socket, code: int) -> None:
    closed = await socket.wait_closed()
    assert closed == code
