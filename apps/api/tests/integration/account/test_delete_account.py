"""Delete my account, through the API (PRODUCT_SPEC.md §7, SECURITY.md §10)."""

import io
import uuid
from typing import Any

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import bindparam, select, text
from tests.images import image_bytes
from tests.support import Outbox, SignInAs

from spendnice.core.audit import AuditEvent, ClientInfo
from spendnice.core.db import SessionFactory
from spendnice.core.errors import ExternalServiceError
from spendnice.core.storage import Storage
from spendnice.modules.account.deletion import DELETE_PER_USER
from spendnice.modules.account.tasks import sweep_deleted_account_files
from spendnice.modules.auth import create_user, start_session
from spendnice.modules.auth.cookie import SESSION_COOKIE

URL = "/api/v1/auth/me"
PASSWORD = "a short sentence"
CONFIRMED = {"current_password": PASSWORD, "confirmation": "DELETE"}
CLIENT = ClientInfo(ip_hash="test", user_agent="test")
# What `fill_account` writes to. Others (emailed links, for one) may be empty.
FILLED = (
    "users",
    "sessions",
    "profiles",
    "preferences",
    "transactions",
    "attachments",
    "category_budget_changes",
    "emergency_funds",
)


async def delete_me(client: AsyncClient, body: dict[str, Any]) -> Response:
    return await client.request("DELETE", URL, json=body)


async def my_id(client: AsyncClient) -> uuid.UUID:
    return uuid.UUID((await client.get(URL)).json()["id"])


def storage_of(client: AsyncClient) -> Storage:
    storage: Storage = client._transport.app.state.storage  # type: ignore[attr-defined]
    return storage


async def keys_under(storage: Storage, prefix: str) -> list[str]:
    client = storage._client
    listed = await client.list_objects_v2(Bucket=storage._bucket, Prefix=prefix)
    return [item["Key"] for item in listed.get("Contents", [])]


async def fill_account(client: AsyncClient) -> None:
    """Something in every table and both kinds of file."""
    created = await client.post(
        "/api/v1/transactions", json={"amount": "450", "category_id": "food", "date": "2026-12-11"}
    )
    assert created.status_code == 201, created.text
    lunch = f"/api/v1/transactions/{created.json()['id']}"
    jpeg = {"content": image_bytes(), "headers": {"Content-Type": "image/jpeg"}}
    deleted = await client.post(
        "/api/v1/transactions", json={"amount": "90", "category_id": "food", "date": "2026-12-10"}
    )
    steps: list[tuple[str, str, dict[str, Any]]] = [
        ("POST", f"{lunch}/attachment", jpeg),
        ("PUT", "/api/v1/profile/photo", jpeg),
        ("PATCH", "/api/v1/profile", {"json": {"city": "Pune"}}),
        ("PATCH", "/api/v1/preferences", {"json": {"theme": "dark"}}),
        ("PUT", "/api/v1/budgets/categories/food", {"json": {"amount": "1,000"}}),
        (
            "PUT",
            "/api/v1/emergency-fund",
            {
                "json": {
                    "essentials": "25,000",
                    "target_months": 6,
                    "current_savings": "50,000",
                    "monthly_contribution": "5,000",
                }
            },
        ),
        # A deleted one waiting for its purge must go too.
        ("DELETE", f"/api/v1/transactions/{deleted.json()['id']}", {}),
    ]
    for method, path, body in steps:
        response = await client.request(method, path, **body)
        assert response.is_success, (method, path, response.text)


async def rows_left(session_factory: SessionFactory, user_id: uuid.UUID) -> dict[str, int]:
    """Count the user's rows in every table that has a user_id, except the audit trail."""
    async with session_factory() as session, session.begin():
        tables = await session.scalars(
            text(
                "select table_name from information_schema.columns"
                " where table_schema = 'public' and column_name = 'user_id'"
                " and table_name <> 'audit_events'"
            )
        )
        counts: dict[str, int] = {}
        for table in tables:
            # The name comes from the catalogue, never from a request; values are bound.
            query = text(f'select count(*) from "{table}" where user_id = :user_id')
            counts[table] = (
                await session.scalar(query.bindparams(bindparam("user_id", user_id))) or 0
            )
        users = text("select count(*) from users where id = :user_id")
        counts["users"] = await session.scalar(users.bindparams(user_id=user_id)) or 0
        return counts


async def test_deletes_the_account_its_data_and_its_files_but_no_one_elses(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory, outbox: Outbox
) -> None:
    storage = storage_of(client)
    await sign_in_as("Bobby Singh")
    await fill_account(client)
    bobby = await my_id(client)
    await sign_in_as("Ananya Iyer")
    await fill_account(client)
    ananya = await my_id(client)
    before = await rows_left(session_factory, ananya)
    assert all(before[table] for table in FILLED), before

    response = await delete_me(client, CONFIRMED)
    assert response.status_code == 204
    assert response.headers["set-cookie"].startswith(f"{SESSION_COOKIE}=")
    assert (await client.get(URL)).status_code == 401
    assert set((await rows_left(session_factory, ananya)).values()) == {0}
    kept = await rows_left(session_factory, bobby)
    # Not sessions: signing in as Ananya on the same client replaced Bobby's.
    assert all(kept[table] for table in FILLED if table != "sessions"), kept

    # The files go in a job, after the commit.
    assert await keys_under(storage, f"attachments/{ananya}/")
    await outbox.deliver(storage)
    assert await keys_under(storage, f"attachments/{ananya}/") == []
    assert await keys_under(storage, f"profile-photos/{ananya}/") == []
    assert len(await keys_under(storage, f"attachments/{bobby}/")) == 1
    assert len(await keys_under(storage, f"profile-photos/{bobby}/")) == 1

    async with session_factory() as session:
        event = await session.scalar(
            select(AuditEvent).where(AuditEvent.event == "account.deleted")
        )
    assert event is not None
    assert event.user_id == ananya
    assert event.details == {}


async def test_ends_every_session_of_the_account(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    ananya = await my_id(client)
    async with session_factory() as session, session.begin():
        await start_session(
            session, ananya, keep_signed_in=True, client=CLIENT, replaced_token=None
        )
    assert (await delete_me(client, CONFIRMED)).status_code == 204
    assert (await rows_left(session_factory, ananya))["sessions"] == 0


@pytest.mark.parametrize(
    ("body", "field", "message"),
    [
        (
            {**CONFIRMED, "current_password": "not my password"},
            "current_password",
            "That isn't your current password.",
        ),
        ({**CONFIRMED, "confirmation": "delete"}, "confirmation", "Type DELETE to confirm."),
        ({**CONFIRMED, "confirmation": ""}, "confirmation", "Type DELETE to confirm."),
    ],
)
async def test_refuses_without_the_password_and_the_typed_word(
    client: AsyncClient,
    sign_in_as: SignInAs,
    session_factory: SessionFactory,
    body: dict[str, Any],
    field: str,
    message: str,
) -> None:
    await sign_in_as("Ananya Iyer")
    ananya = await my_id(client)
    response = await delete_me(client, body)
    assert response.status_code == 422
    assert response.json()["error"]["field_errors"] == {field: message}
    assert (await rows_left(session_factory, ananya))["users"] == 1


async def test_refuses_people_who_are_not_signed_in(client: AsyncClient) -> None:
    assert (await delete_me(client, CONFIRMED)).status_code == 401


async def test_refuses_fields_it_does_not_know(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    response = await delete_me(client, {**CONFIRMED, "user_id": str(uuid.uuid4())})
    assert response.status_code == 422


async def test_an_account_without_a_password_cannot_be_deleted_by_guessing(
    client: AsyncClient, session_factory: SessionFactory
) -> None:
    """People who only use Google add a password first (Settings offers the link)."""
    async with session_factory() as session, session.begin():
        outcome = await create_user(
            session,
            email="googler@example.com",
            password_hash=None,
            client=CLIENT,
            google_sub="google-1",
        )
        assert outcome.user_id is not None
        token, _ = await start_session(
            session, outcome.user_id, keep_signed_in=True, client=CLIENT, replaced_token=None
        )
    client.cookies.set(SESSION_COOKIE, token)
    response = await delete_me(client, CONFIRMED)
    assert response.status_code == 422
    assert response.json()["error"]["field_errors"] == {
        "current_password": "That isn't your current password."
    }


async def test_limits_attempts(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    wrong = {**CONFIRMED, "current_password": "not my password"}
    for _ in range(DELETE_PER_USER.max_hits):
        assert (await delete_me(client, wrong)).status_code == 422
    assert (await delete_me(client, CONFIRMED)).status_code == 429


async def test_the_email_can_sign_up_again_afterwards(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    first = await my_id(client)
    assert (await delete_me(client, CONFIRMED)).status_code == 204
    await sign_in_as("Ananya Iyer")
    assert await my_id(client) != first


async def test_retries_when_storage_fails_and_the_sweep_catches_late_files(
    client: AsyncClient,
    sign_in_as: SignInAs,
    outbox: Outbox,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    storage = storage_of(client)
    await sign_in_as("Ananya Iyer")
    await fill_account(client)
    ananya = await my_id(client)
    assert (await delete_me(client, CONFIRMED)).status_code == 204
    jobs = list(outbox.jobs)

    real = Storage.delete_prefix

    async def fails(self: Storage, prefix: str) -> int:
        raise ExternalServiceError("storage is down")

    monkeypatch.setattr(Storage, "delete_prefix", fails)
    # Raised, so Procrastinate tries again later.
    with pytest.raises(ExternalServiceError):
        await outbox.deliver(storage)
    monkeypatch.setattr(Storage, "delete_prefix", real)
    assert await keys_under(storage, f"attachments/{ananya}/")
    outbox.jobs = jobs
    await outbox.deliver(storage)
    assert await keys_under(storage, f"attachments/{ananya}/") == []

    # A photo that finished uploading after the job ran: the daily sweep finds it.
    late = f"profile-photos/{ananya}/{uuid.uuid4()}"
    await storage.put_private(late, io.BytesIO(b"late"), content_type="image/jpeg")
    outbox.jobs = [(sweep_deleted_account_files, {})]
    await outbox.deliver(storage)
    assert await keys_under(storage, f"profile-photos/{ananya}/") == []
