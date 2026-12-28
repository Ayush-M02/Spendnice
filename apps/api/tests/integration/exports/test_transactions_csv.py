"""Downloading transactions as CSV, through the API."""

import csv
import io
from typing import Any

from httpx import AsyncClient
from sqlalchemy import select
from tests.support import SignInAs

from spendnice.core.audit import AuditEvent
from spendnice.core.db import SessionFactory
from spendnice.modules.exports.router import EXPORTS_PER_USER

URL = "/api/v1/exports/transactions.csv"
TRANSACTIONS = "/api/v1/transactions"


async def add(client: AsyncClient, **body: Any) -> None:
    defaults = {"amount": "450", "category_id": "food", "date": "2026-12-11"}
    response = await client.post(TRANSACTIONS, json=defaults | body)
    assert response.status_code == 201, response.text


def rows_of(text: str) -> list[list[str]]:
    assert text.startswith("\ufeff")
    return list(csv.reader(io.StringIO(text[1:])))


async def test_exports_every_matching_transaction(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    await add(client, amount="1,234.50", payment_method="credit_card")
    await add(
        client,
        type="income",
        category_id="salary",
        amount="60000",
        date="2026-12-01",
        payment_method="net_banking",
    )
    response = await client.get(URL)
    assert response.status_code == 200
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert response.headers["content-disposition"].startswith(
        'attachment; filename="spendnice-transactions-'
    )
    assert response.headers["cache-control"] == "private, no-store"
    assert rows_of(response.text) == [
        ["Date", "Category", "Type", "Payment method", "Amount", "Source"],
        ["11 Dec 2026", "Food & Dining", "Expense", "Credit card", "-1234.50", "Manual"],
        ["01 Dec 2026", "Salary", "Income", "Net banking", "60000.00", "Manual"],
    ]


async def test_uses_the_lists_filters_and_sort(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    await add(client, amount="300")
    await add(client, amount="900")
    await add(client, amount="120", category_id="trans")
    response = await client.get(URL, params={"category_id": "food", "sort": "largest"})
    assert [row[4] for row in rows_of(response.text)[1:]] == ["-900.00", "-300.00"]
    response = await client.get(URL, params={"category_id": "trans"})
    assert [row[4] for row in rows_of(response.text)[1:]] == ["-120.00"]


async def test_only_their_own_and_not_deleted(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    await add(client, amount="450")
    response = await client.post(
        TRANSACTIONS, json={"amount": "1", "category_id": "food", "date": "2026-12-11"}
    )
    await client.delete(f"{TRANSACTIONS}/{response.json()['id']}")
    assert [row[4] for row in rows_of((await client.get(URL)).text)[1:]] == ["-450.00"]
    await sign_in_as("Rohan Mehta")
    assert rows_of((await client.get(URL)).text)[1:] == []


async def test_needs_a_session_and_is_limited(client: AsyncClient, sign_in_as: SignInAs) -> None:
    assert (await client.get(URL)).status_code == 401
    await sign_in_as("Ananya Iyer")
    for _ in range(EXPORTS_PER_USER.max_hits):
        assert (await client.get(URL)).status_code == 200
    assert (await client.get(URL)).status_code == 429


async def test_records_the_export_without_the_data(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    await add(client)
    await client.get(URL)
    async with session_factory() as session:
        event = await session.scalar(select(AuditEvent).where(AuditEvent.event == "data.exported"))
    assert event is not None
    assert event.details == {"kind": "transactions_csv", "rows": 1}
