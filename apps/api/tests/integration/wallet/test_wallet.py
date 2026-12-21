"""The Wallet View's figures, through the API. Finished months keep the results fixed."""

import datetime as dt
from typing import Any

import pytest
from httpx import AsyncClient
from tests.support import SignInAs

from spendnice.core.dates import today_for
from spendnice.core.db import SessionFactory
from spendnice.modules.auth import find_user_id
from spendnice.modules.categories import CATEGORIES_BY_ID
from spendnice.modules.transactions import (
    NewTransaction,
    PaymentMethod,
    Source,
    record_transactions,
)

SUMMARY = "/api/v1/wallet/summary"
FOOD = "/api/v1/wallet/categories/food"
OCTOBER = {"m": "2026-10"}
type Row = tuple[str, str, int]


class _India:
    timezone = "Asia/Kolkata"


TODAY = today_for(_India())

# September, then October, then one row either side of each month's edge.
HISTORY: tuple[Row, ...] = (
    ("2026-09-01", "salary", 60_000),
    ("2026-09-02", "xsave", 5_000),
    ("2026-09-10", "food", 1_000),
    ("2026-09-30", "rent", 9_000),
    ("2026-10-01", "salary", 60_000),
    ("2026-10-02", "xsave", 10_000),
    ("2026-10-03", "rent", 12_000),
    ("2026-10-05", "xcard", 8_420),
    ("2026-10-06", "xcash", 2_000),
    ("2026-10-07", "xself", 3_000),
    ("2026-10-12", "food", 500),
    ("2026-10-31", "food", 2_500),
    ("2026-11-01", "shop", 7_000),
)


async def record(
    session_factory: SessionFactory, *rows: Row, email: str = "ananya@example.com"
) -> None:
    entries = [
        NewTransaction(
            date=dt.date.fromisoformat(day),
            description=f"{category_id} on {day}",
            type=CATEGORIES_BY_ID[category_id].type,
            category_id=category_id,
            amount_paise=rupees * 100,
            payment_method=PaymentMethod.UPI,
        )
        for day, category_id, rupees in rows
    ]
    async with session_factory() as session, session.begin():
        user_id = await find_user_id(session, email)
        assert user_id is not None
        await record_transactions(session, user_id, entries, source=Source.MANUAL)


async def get(client: AsyncClient, url: str = SUMMARY, **params: str) -> dict[str, Any]:
    response = await client.get(url, params=params)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


async def test_a_month_adds_up(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    await record(session_factory, *HISTORY)
    assert await get(client, **OCTOBER) == {
        "today": TODAY.isoformat(),
        "first_transaction_date": "2026-09-01",
        "transactions_recorded": 13,
        "period": {
            "mode": "month",
            "date_from": "2026-10-01",
            "date_to": "2026-10-31",
            "is_partial": False,
            "earlier_from": "2026-09-01",
            "later_from": "2026-11-01",
        },
        "kpis": {
            "starting_amount_paise": 45_000_00,
            "income_paise": 60_000_00,
            "total_expenses_paise": 15_000_00,
            "saved_paise": 10_000_00,
            "available_balance_paise": 80_000_00,
            "spend_split": {
                "spent_paise": 15_000_00,
                "saved_paise": 10_000_00,
                "available_paise": 80_000_00,
            },
        },
        "comparison": {
            "date_from": "2026-09-01",
            "date_to": "2026-09-30",
            # September started from nothing.
            "starting_amount_change_tenths": None,
            "total_expenses_change_tenths": 500,
        },
        "categories": [
            {"category_id": "rent", "amount_paise": 12_000_00, "share_tenths": 800},
            {"category_id": "food", "amount_paise": 3_000_00, "share_tenths": 200},
        ],
    }


async def test_nothing_is_compared_with_days_before_the_first_transaction(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    await record(session_factory, *HISTORY)
    assert (await get(client, m="2026-09"))["comparison"] is None


async def test_the_starting_amount_is_compared_with_the_one_before(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    await record(session_factory, *HISTORY)
    comparison = (await get(client, m="2026-11"))["comparison"]
    # From 45,000 to 80,000.
    assert comparison["starting_amount_change_tenths"] == 778


async def test_a_week_and_a_custom_period(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    await record(session_factory, *HISTORY)
    week = await get(client, mode="week", **{"from": "2026-10-14"})
    assert (week["period"]["date_from"], week["period"]["date_to"]) == ("2026-10-12", "2026-10-18")
    assert week["kpis"]["total_expenses_paise"] == 500_00
    custom = await get(client, mode="custom", **{"from": "2026-10-31", "to": "2026-11-01"})
    assert custom["kpis"]["total_expenses_paise"] == 9_500_00
    assert custom["period"]["earlier_from"] is None


async def test_shows_the_current_month_so_far_by_default(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    await record(session_factory, (TODAY.isoformat(), "food", 450))
    body = await get(client)
    assert body["period"]["date_from"] == TODAY.replace(day=1).isoformat()
    assert body["period"]["date_to"] == TODAY.isoformat()
    assert body["period"]["later_from"] is None
    assert body["kpis"]["available_balance_paise"] == -450_00


async def test_a_new_user_starts_from_zero(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    body = await get(client)
    assert body["first_transaction_date"] is None
    assert body["transactions_recorded"] == 0
    assert body["categories"] == []
    assert body["comparison"] is None
    assert body["kpis"]["available_balance_paise"] == 0


async def test_deleted_transactions_do_not_count(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    await record(session_factory, ("2026-10-12", "food", 500))
    listed = (await client.get("/api/v1/transactions")).json()["items"]
    await client.delete(f"/api/v1/transactions/{listed[0]['id']}")
    body = await get(client, **OCTOBER)
    assert (body["transactions_recorded"], body["categories"]) == (0, [])
    assert (await get(client, FOOD, **OCTOBER))["transaction_count"] == 0


async def test_a_category_shows_its_figures_and_newest_transactions(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    more = [(f"2026-10-{day}", "food", 100) for day in range(20, 25)]
    await record(session_factory, *HISTORY, *more)
    body = await get(client, FOOD, **OCTOBER)
    assert (body["amount_paise"], body["change_paise"]) == (3_500_00, 2_500_00)
    assert body["share_tenths"] == 226  # 3,500 of 15,500
    assert body["compared_with"] == {"date_from": "2026-09-01", "date_to": "2026-09-30"}
    assert body["transaction_count"] == 7
    assert [row["date"][-2:] for row in body["transactions"]] == ["31", "24", "23", "22", "21"]
    assert {row["category_id"] for row in body["transactions"]} == {"food"}


@pytest.mark.parametrize("category_id", ["salary", "xsave", "nope"])
async def test_only_expense_categories_have_details(
    client: AsyncClient, sign_in_as: SignInAs, category_id: str
) -> None:
    await sign_in_as("Ananya Iyer")
    assert (await client.get(f"/api/v1/wallet/categories/{category_id}")).status_code == 404


async def test_never_shows_another_users_money(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    await record(session_factory, *HISTORY)
    await sign_in_as("Rohan Mehta")
    await record(session_factory, ("2026-10-12", "food", 40), email="rohan@example.com")
    body = await get(client, **OCTOBER)
    assert body["transactions_recorded"] == 1
    assert body["first_transaction_date"] == "2026-10-12"
    assert body["kpis"]["available_balance_paise"] == -40_00
    detail = await get(client, FOOD, **OCTOBER)
    assert (detail["amount_paise"], detail["share_tenths"]) == (40_00, 1000)
    assert (detail["transaction_count"], len(detail["transactions"])) == (1, 1)


@pytest.mark.parametrize("url", [SUMMARY, FOOD])
@pytest.mark.parametrize(
    ("params", "errors"),
    [
        ({"m": "2026-13"}, {"m": "Pick a date."}),
        ({"m": "2026-8"}, {"m": "Pick a date."}),
        ({"m": "2026-08"}, {"m": "Date is too far back."}),
        ({"m": "9999-12"}, {"m": "Date can't be in the future."}),
        ({"mode": "week", "from": "9999-12-31"}, {"from": "Date can't be in the future."}),
        ({"mode": "custom"}, {"from": "Pick a date.", "to": "Pick a date."}),
        (
            {"mode": "custom", "from": "2026-10-02", "to": "2026-10-01"},
            {"from": "The start date must be on or before the end date."},
        ),
    ],
)
async def test_refuses_a_bad_period(
    client: AsyncClient,
    sign_in_as: SignInAs,
    url: str,
    params: dict[str, str],
    errors: dict[str, str],
) -> None:
    await sign_in_as("Ananya Iyer")
    response = await client.get(url, params=params)
    assert response.status_code == 422, response.text
    assert response.json()["error"]["field_errors"] == errors


@pytest.mark.parametrize("params", [{"mode": "year"}, {"user_id": "someone"}, {"m": "0000-01"}])
async def test_refuses_unknown_parameters(
    client: AsyncClient, sign_in_as: SignInAs, params: dict[str, str]
) -> None:
    await sign_in_as("Ananya Iyer")
    assert (await client.get(SUMMARY, params=params)).status_code == 422


@pytest.mark.parametrize("url", [SUMMARY, FOOD])
async def test_needs_a_session(client: AsyncClient, url: str) -> None:
    assert (await client.get(url)).status_code == 401
