import asyncio
import uuid

from httpx import AsyncClient, Response
from sqlalchemy import delete, func, select
from tests.support import BREACHED_PASSWORD, Outbox, ReadLogs

from spendnice.core.audit import AuditEvent, ClientInfo
from spendnice.core.db import Database, SessionFactory
from spendnice.modules.auth import create_user
from spendnice.modules.auth.cookie import SESSION_COOKIE
from spendnice.modules.auth.models import User
from spendnice.modules.preferences.models import Preferences
from spendnice.modules.profile.models import Profile

FORM = {
    "full_name": "Ananya Iyer",
    "email": "Ananya@Example.com",
    "password": "a short sentence",
}


async def sign_up(client: AsyncClient, **changes: str) -> Response:
    return await client.post("/api/v1/auth/sign-up", json=FORM | changes)


async def test_creates_a_user_with_a_profile_and_default_preferences(
    client: AsyncClient, session_factory: SessionFactory
) -> None:
    response = await sign_up(client)
    assert response.status_code == 204
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{SESSION_COOKIE}=")
    assert "httponly" in cookie.lower()
    assert (await client.get("/api/v1/auth/me")).json()["email"] == "ananya@example.com"

    async with session_factory() as session:
        user = (await session.scalars(select(User))).one()
        profile = (await session.scalars(select(Profile))).one()
        preferences = (await session.scalars(select(Preferences))).one()
    assert (user.email, user.email_verified_at) == ("ananya@example.com", None)
    assert user.password_hash is not None
    assert user.password_hash.startswith("$argon2id$")
    assert profile.user_id == preferences.user_id == user.id
    assert (profile.full_name, profile.timezone) == ("Ananya Iyer", "Asia/Kolkata")
    assert profile.household_type is None
    assert (preferences.theme, preferences.warn_threshold_pct) == ("system", 80)
    assert preferences.large_expense_paise == 5_000_00


async def test_a_taken_email_is_refused_and_changes_nothing(
    client: AsyncClient, session_factory: SessionFactory, outbox: Outbox
) -> None:
    await sign_up(client)
    client.cookies.clear()
    second = await sign_up(client, email="ANANYA@example.com", full_name="Someone Else")
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "EMAIL_REGISTERED"
    assert "set-cookie" not in second.headers
    assert await outbox.deliver() == []
    async with session_factory() as session:
        assert (await session.scalars(select(Profile.full_name))).all() == ["Ananya Iyer"]
        events = (await session.scalars(select(AuditEvent.event))).all()
    assert sorted(events) == ["auth.sign_up", "auth.sign_up_email_taken"]


async def test_racing_sign_ups_create_one_account(database: Database) -> None:
    # Real connections: a shared test transaction would hide the race.
    email = f"{uuid.uuid4()}@example.com"
    client = ClientInfo(ip_hash=email, user_agent="test")

    async def attempt() -> bool:
        async with database.session_factory() as session, session.begin():
            outcome = await create_user(session, email=email, password_hash="x", client=client)
            return outcome.is_new

    created = await asyncio.gather(*(attempt() for _ in range(5)))
    assert sorted(created) == [False] * 4 + [True]
    async with database.session_factory() as session, session.begin():
        assert await session.scalar(select(func.count()).where(User.email == email)) == 1
        # These commits are real, and audit events outlive the user, so clean up both.
        await session.execute(delete(User).where(User.email == email))
        await session.execute(delete(AuditEvent).where(AuditEvent.ip_hash == email))


async def test_refuses_a_breached_password_beside_the_field(client: AsyncClient) -> None:
    response = await sign_up(client, password=BREACHED_PASSWORD)
    assert response.status_code == 422
    assert response.json()["error"]["field_errors"] == {
        "password": "This password has appeared in a data breach. Choose a different one."
    }


async def test_reports_every_bad_field_without_echoing_it(
    client: AsyncClient, log_lines: ReadLogs
) -> None:
    response = await sign_up(client, email="nope", full_name=" ", password="tooshort")
    assert response.json()["error"]["field_errors"] == {
        "email": "Enter an email like name@example.com.",
        "full_name": "Enter your name.",
        "password": "Use at least 12 characters.",
    }
    assert "tooshort" not in response.text + str(log_lines())


async def test_limits_sign_ups_per_email(client: AsyncClient) -> None:
    statuses = [(await sign_up(client)).status_code for _ in range(4)]
    assert statuses == [204, 409, 409, 429]


async def test_limits_sign_ups_per_address(client: AsyncClient) -> None:
    statuses = [
        (await sign_up(client, email=f"user{n}@example.com")).status_code for n in range(11)
    ]
    assert statuses == [204] * 10 + [429]


async def test_refuses_another_site(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/sign-up", json=FORM, headers={"Origin": "https://evil.example"}
    )
    assert response.status_code == 403
