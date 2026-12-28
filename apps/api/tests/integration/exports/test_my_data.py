"""Export my data, through the API (PRODUCT_SPEC.md §7, SECURITY.md §10)."""

import csv
import io
import json
import zipfile
from typing import Any

from httpx import AsyncClient, Response
from sqlalchemy import select
from tests.images import image_bytes
from tests.support import SignInAs

from spendnice.core.audit import AuditEvent, ClientInfo
from spendnice.core.db import SessionFactory
from spendnice.modules.auth import start_session
from spendnice.modules.auth.models import User
from spendnice.modules.exports.router import EXPORTS_PER_USER
from spendnice.modules.transactions.models import Attachment

URL = "/api/v1/exports/my-data"
PASSWORD = "a short sentence"


async def export(client: AsyncClient, password: str = PASSWORD) -> Response:
    return await client.post(URL, json={"current_password": password})


def unzip(response: Response) -> dict[str, str]:
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        return {name: archive.read(name).decode("utf-8") for name in archive.namelist()}


async def add(client: AsyncClient, **body: Any) -> str:
    defaults = {"amount": "450", "category_id": "food", "date": "2026-12-11"}
    response = await client.post("/api/v1/transactions", json=defaults | body)
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


async def test_holds_everything_about_the_person_as_json_and_csv(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Bobby Singh")
    await add(client, amount="777")
    # A session of his that the next sign-in leaves alone, so hers can be told apart.
    async with session_factory() as session, session.begin():
        bobby = await session.scalar(select(User.id).where(User.email == "bobby@example.com"))
        assert bobby is not None
        await start_session(
            session,
            bobby,
            keep_signed_in=True,
            client=ClientInfo(ip_hash="test", user_agent="test"),
            replaced_token=None,
        )
    await sign_in_as("Ananya Iyer")
    lunch = await add(client, amount="1,234.50")
    jpeg: dict[str, Any] = {"content": image_bytes(), "headers": {"Content-Type": "image/jpeg"}}
    steps: list[tuple[str, str, dict[str, Any]]] = [
        ("POST", f"/api/v1/transactions/{lunch}/attachment", jpeg),
        ("PUT", "/api/v1/profile/photo", jpeg),
        ("PATCH", "/api/v1/profile", {"json": {"city": "Pune"}}),
        ("PUT", "/api/v1/budgets/categories/food", {"json": {"amount": "1,000"}}),
    ]
    for method, path, body in steps:
        assert (await client.request(method, path, **body)).is_success

    response = await export(client)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert response.headers["content-disposition"].startswith(
        'attachment; filename="spendnice-data-'
    )
    assert response.headers["cache-control"] == "private, no-store"
    files = unzip(response)
    assert sorted(files) == ["spendnice-data.json", "transactions.csv"]

    data = json.loads(files["spendnice-data.json"])
    assert sorted(data) == [
        "account",
        "budgets",
        "emergency_fund",
        "exported_at",
        "preferences",
        "profile",
        "security_events",
        "transactions",
    ]
    assert data["account"]["email"] == "ananya@example.com"
    assert data["account"]["has_password"] is True
    assert len(data["account"]["sessions"]) == 1
    assert data["profile"]["city"] == "Pune"
    assert data["profile"]["has_photo"] is True
    # Only hers, in paise, with the receipt described but not included.
    [transaction] = data["transactions"]
    assert transaction["amount_paise"] == 123450
    assert transaction["attachment"]["mime_type"] == "image/jpeg"
    assert data["budgets"]["categories"]["food"][0]["amount_paise"] == 100000
    assert data["emergency_fund"] is None
    assert "auth.sign_in" in {event["event"] for event in data["security_events"]}
    # Her own events only: Bobby signed in too.
    ananya = (await client.get("/api/v1/auth/me")).json()["id"]
    async with session_factory() as session:
        hers = await session.scalars(
            select(AuditEvent.event)
            .where(AuditEvent.user_id == ananya)
            .order_by(AuditEvent.created_at)
        )
        # The last is this export's own.
        assert [event["event"] for event in data["security_events"]] == list(hers)[:-1]

    rows = list(csv.reader(io.StringIO(files["transactions.csv"].removeprefix("\ufeff"))))
    assert rows[1] == ["11 Dec 2026", "Food & Dining", "Expense", "UPI", "-1234.50", "Manual"]
    assert len(rows) == 2


async def test_leaves_out_secrets_and_file_locations(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    lunch = await add(client)
    receipt: dict[str, Any] = {"content": image_bytes(), "headers": {"Content-Type": "image/jpeg"}}
    assert (await client.post(f"/api/v1/transactions/{lunch}/attachment", **receipt)).is_success
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.email == "ananya@example.com"))
        storage_key = await session.scalar(select(Attachment.storage_key))
    assert user is not None
    assert user.password_hash is not None

    text = unzip(await export(client))["spendnice-data.json"]
    assert storage_key is not None
    for secret in (user.password_hash, storage_key, "profile-photos/", "token", "google_sub"):
        assert secret not in text
    assert "description" not in text


async def test_records_the_export_without_the_data(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    await add(client)
    assert (await export(client)).status_code == 200
    async with session_factory() as session:
        event = await session.scalar(
            select(AuditEvent).where(
                AuditEvent.event == "data.exported", AuditEvent.details["kind"].astext == "my_data"
            )
        )
    assert event is not None
    assert event.details == {"kind": "my_data", "rows": 1}


async def test_asks_for_the_password(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    response = await export(client, "not my password")
    assert response.status_code == 422
    assert response.json()["error"]["field_errors"] == {
        "current_password": "That isn't your current password."
    }
    assert (await client.post(URL, json={})).status_code == 422
    assert (await client.post(URL, json={"current_password": PASSWORD, "x": 1})).status_code == 422


async def test_refuses_people_who_are_not_signed_in(client: AsyncClient) -> None:
    assert (await export(client)).status_code == 401


async def test_shares_the_hourly_limit_with_csv_export(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    for _ in range(EXPORTS_PER_USER.max_hits - 1):
        assert (await client.get("/api/v1/exports/transactions.csv")).status_code == 200
    assert (await export(client, "not my password")).status_code == 422
    # Wrong passwords count too, so nobody guesses ten an hour and more.
    assert (await export(client)).status_code == 429
