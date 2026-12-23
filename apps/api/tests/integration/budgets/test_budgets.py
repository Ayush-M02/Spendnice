"""Budgets through the API: settings, category budgets, the month overview and vs actual."""

import asyncio
import datetime as dt
import uuid
from typing import Any

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import delete
from tests.support import SignInAs

from spendnice.core.audit import AuditEvent, ClientInfo
from spendnice.core.dates import add_months, days_in_month, today_for, whole_months_before
from spendnice.core.db import Database, SessionFactory
from spendnice.modules.auth import create_user, find_user_id
from spendnice.modules.auth.models import User
from spendnice.modules.budgets import repository
from spendnice.modules.budgets.domain.amount import BudgetPeriod
from spendnice.modules.categories import CATEGORIES_BY_ID
from spendnice.modules.transactions import (
    NewTransaction,
    PaymentMethod,
    Source,
    record_transactions,
)

URL = "/api/v1/budgets"
OVERALL = f"{URL}/overall"
PERIOD = f"{URL}/category-period"
VS_ACTUAL = f"{URL}/vs-actual"
OVERALL_BODY = {"amount": "40,000", "period": "monthly", "start_date": "2026-12-01"}


class _India:
    timezone = "Asia/Kolkata"


TODAY = today_for(_India())
THIS = TODAY.replace(day=1)
PREVIOUS = add_months(THIS, -1)


def category(category_id: str) -> str:
    return f"{URL}/categories/{category_id}"


def ok(response: Response) -> dict[str, Any]:
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def month_key(day: dt.date) -> str:
    return day.strftime("%Y-%m")


async def record(
    session_factory: SessionFactory, email: str, *rows: tuple[dt.date, str, int]
) -> None:
    entries = [
        NewTransaction(
            date=day,
            description=category_id,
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


async def test_a_new_user_has_no_budgets(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    body = ok(await client.get(URL))
    assert body["month"] == {
        "month": THIS.isoformat(),
        "date_to": TODAY.isoformat(),
        "is_partial": TODAY.day < days_in_month(TODAY),
        "earlier_month": PREVIOUS.isoformat() if dt.date(2026, 9, 1) <= PREVIOUS else None,
        "later_month": None,
    }
    assert body["settings"] == {
        "overall_amount_paise": None,
        "overall_period": "monthly",
        "overall_start_date": None,
        "category_period": "monthly",
    }
    assert body["spent_paise"] == 0
    assert body["overall"] is None
    assert body["categories"] == []
    assert body["allocation"] == {
        "allocated_paise": 0,
        "remaining_paise": None,
        "is_over_allocated": False,
    }


async def test_saves_the_overall_budget_and_shows_the_months_figures(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    saved = ok(await client.put(OVERALL, json=OVERALL_BODY))
    assert saved == {
        "overall_amount_paise": 40_000_00,
        "overall_period": "monthly",
        "overall_start_date": "2026-12-01",
        "category_period": "monthly",
    }
    await record(
        session_factory,
        "ananya@example.com",
        (THIS, "food", 3_000),
        (THIS, "rent", 12_000),
        # Not expenses: income and transfers, even to savings.
        (THIS, "salary", 60_000),
        (THIS, "xsave", 10_000),
        (THIS, "xcard", 5_000),
        # Another month.
        (PREVIOUS, "food", 9_999),
    )
    body = ok(await client.get(URL))
    assert body["spent_paise"] == 15_000_00
    assert body["overall"] == {
        "budget_paise": 40_000_00,
        "spent_paise": 15_000_00,
        "left_paise": 25_000_00,
        "used_percent": 38,  # 37.5 rounds up
        "is_over": False,
    }


async def test_a_weekly_overall_budget_counts_for_each_seven_days(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    ok(await client.put(OVERALL, json=OVERALL_BODY | {"amount": "7,000", "period": "weekly"}))
    body = ok(await client.get(URL, params={"month": month_key(THIS)}))
    assert body["overall"]["budget_paise"] == 1_000_00 * days_in_month(THIS)
    assert body["settings"]["overall_amount_paise"] == 7_000_00


async def test_category_budgets_with_spending_and_allocation(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    ok(await client.put(OVERALL, json=OVERALL_BODY))
    assert ok(await client.put(category("food"), json={"amount": "5,000"})) == {
        "category_id": "food",
        "amount_paise": 5_000_00,
    }
    ok(await client.put(category("ent"), json={"amount": "2,000"}))
    ok(await client.put(category("shop"), json={"amount": "8,000"}))
    await record(
        session_factory,
        "ananya@example.com",
        (THIS, "food", 5_600),
        (THIS, "shop", 2_000),
    )
    body = ok(await client.get(URL))
    # Largest budget first.
    assert [(c["category_id"], c["amount_paise"]) for c in body["categories"]] == [
        ("shop", 8_000_00),
        ("food", 5_000_00),
        ("ent", 2_000_00),
    ]
    food = body["categories"][1]["usage"]
    assert food == {
        "budget_paise": 5_000_00,
        "spent_paise": 5_600_00,
        "left_paise": -600_00,
        "used_percent": 112,
        "is_over": True,
    }
    assert body["categories"][2]["usage"]["spent_paise"] == 0
    assert body["allocation"] == {
        "allocated_paise": 15_000_00,
        "remaining_paise": 25_000_00,
        "is_over_allocated": False,
    }


async def test_category_budgets_can_add_up_to_more_than_the_overall_one(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    ok(await client.put(OVERALL, json=OVERALL_BODY | {"amount": "5,000"}))
    ok(await client.put(category("food"), json={"amount": "6,000"}))
    assert ok(await client.get(URL))["allocation"] == {
        "allocated_paise": 6_000_00,
        "remaining_paise": -1_000_00,
        "is_over_allocated": True,
    }


async def test_changing_the_category_period_keeps_the_amounts(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    ok(await client.put(category("food"), json={"amount": "700"}))
    saved = ok(await client.put(PERIOD, json={"period": "weekly"}))
    assert saved["category_period"] == "weekly"
    # Category budgets do not need an overall budget.
    assert saved["overall_amount_paise"] is None
    body = ok(await client.get(URL))
    assert body["categories"][0]["amount_paise"] == 700_00
    assert body["categories"][0]["usage"]["budget_paise"] == 100_00 * days_in_month(THIS)


async def test_saving_the_overall_budget_keeps_the_category_period(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    ok(await client.put(PERIOD, json={"period": "weekly"}))
    saved = ok(await client.put(OVERALL, json=OVERALL_BODY))
    assert saved["category_period"] == "weekly"
    changed = ok(await client.put(OVERALL, json=OVERALL_BODY | {"amount": "45,000.50"}))
    assert changed["overall_amount_paise"] == 45_000_50


async def test_two_first_saves_at_once_keep_each_others_setting(database: Database) -> None:
    # Real connections: a shared test transaction would hide the race.
    email = f"{uuid.uuid4()}@example.com"
    async with database.session_factory() as session, session.begin():
        outcome = await create_user(
            session,
            email=email,
            password_hash="x",
            client=ClientInfo(ip_hash=email, user_agent="test"),
        )
    user_id = outcome.user_id
    assert user_id is not None

    async def save_overall() -> None:
        async with database.session_factory() as session, session.begin():
            await repository.save_overall(
                session,
                user_id,
                amount=40_000_00,
                period=BudgetPeriod.MONTHLY,
                start_date=dt.date(2026, 12, 1),
            )

    try:
        # The period's first save holds the new row; the overall budget's waits for it, then
        # must keep the period it finds.
        async with database.session_factory() as first, first.begin():
            await repository.save_category_period(first, user_id, BudgetPeriod.WEEKLY)
            second = asyncio.create_task(save_overall())
            await asyncio.sleep(0.3)
            assert not second.done()
        await second
        async with database.session_factory() as session:
            saved = await repository.find_settings(session, user_id)
        assert saved is not None
        assert (saved.overall_amount_paise, saved.category_period) == (
            40_000_00,
            BudgetPeriod.WEEKLY,
        )
    finally:
        async with database.session_factory() as session, session.begin():
            # These commits are real, and audit events outlive the user, so clean up both.
            await session.execute(delete(User).where(User.id == user_id))
            await session.execute(delete(AuditEvent).where(AuditEvent.ip_hash == email))


async def test_editing_and_removing_a_category_budget(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    ok(await client.put(category("food"), json={"amount": "5,000"}))
    ok(await client.put(category("food"), json={"amount": "6,000"}))
    assert [c["amount_paise"] for c in ok(await client.get(URL))["categories"]] == [6_000_00]
    assert (await client.delete(category("food"))).status_code == 204
    assert ok(await client.get(URL))["categories"] == []
    assert (await client.delete(category("food"))).status_code == 404


@pytest.mark.parametrize("category_id", ["salary", "xsave", "nope", "FOOD"])
async def test_only_expense_categories_can_have_a_budget(
    client: AsyncClient, sign_in_as: SignInAs, category_id: str
) -> None:
    await sign_in_as("Ananya Iyer")
    assert (await client.put(category(category_id), json={"amount": "500"})).status_code == 404
    assert (await client.delete(category(category_id))).status_code == 404


@pytest.mark.parametrize(
    ("amount", "message"),
    [
        ("0", "Amount must be more than ₹0."),
        ("", "Enter an amount."),
        ("abc", "Enter an amount like 450 or 450.50."),
        ("1,00,00,000.01", "That looks too large. Check the amount."),
    ],
)
async def test_refuses_bad_amounts(
    client: AsyncClient, sign_in_as: SignInAs, amount: str, message: str
) -> None:
    await sign_in_as("Ananya Iyer")
    for url, body in [
        (OVERALL, OVERALL_BODY | {"amount": amount}),
        (category("food"), {"amount": amount}),
    ]:
        response = await client.put(url, json=body)
        assert response.status_code == 422, response.text
        assert response.json()["error"]["field_errors"] == {"amount": message}


async def test_the_largest_amount_is_allowed(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    ok(await client.put(OVERALL, json=OVERALL_BODY | {"amount": "1,00,00,000"}))
    ok(await client.put(category("food"), json={"amount": "1,00,00,000"}))


@pytest.mark.parametrize(
    ("start_date", "message"),
    [("2026-08-31", "Date is too far back."), ("", "Pick a date."), (None, "Pick a date.")],
)
async def test_refuses_a_start_date_before_september_2026(
    client: AsyncClient, sign_in_as: SignInAs, start_date: str | None, message: str
) -> None:
    await sign_in_as("Ananya Iyer")
    response = await client.put(OVERALL, json=OVERALL_BODY | {"start_date": start_date})
    assert response.status_code == 422, response.text
    assert response.json()["error"]["field_errors"] == {"start_date": message}


async def test_a_start_date_may_be_in_the_future(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    later = add_months(TODAY, 2).isoformat()
    saved = ok(await client.put(OVERALL, json=OVERALL_BODY | {"start_date": later}))
    assert saved["overall_start_date"] == later


@pytest.mark.parametrize(
    "body",
    [
        OVERALL_BODY | {"period": "yearly"},
        {k: v for k, v in OVERALL_BODY.items() if k != "period"},
        OVERALL_BODY | {"amount": 40000},
        OVERALL_BODY | {"user_id": "someone"},
    ],
)
async def test_refuses_other_overall_shapes(
    client: AsyncClient, sign_in_as: SignInAs, body: dict[str, Any]
) -> None:
    await sign_in_as("Ananya Iyer")
    assert (await client.put(OVERALL, json=body)).status_code == 422


@pytest.mark.parametrize("body", [{"period": "daily"}, {}, {"period": "weekly", "x": 1}])
async def test_refuses_other_period_shapes(
    client: AsyncClient, sign_in_as: SignInAs, body: dict[str, Any]
) -> None:
    await sign_in_as("Ananya Iyer")
    assert (await client.put(PERIOD, json=body)).status_code == 422


@pytest.mark.parametrize("url", [URL, VS_ACTUAL])
@pytest.mark.parametrize(
    ("month", "message"),
    [
        (month_key(add_months(TODAY, 1)), "Date can't be in the future."),
        ("2026-08", "Date is too far back."),
        ("2026-13", "Pick a date."),
        ("12-2026", "Pick a date."),
    ],
)
async def test_refuses_months_that_cannot_be_shown(
    client: AsyncClient, sign_in_as: SignInAs, url: str, month: str, message: str
) -> None:
    await sign_in_as("Ananya Iyer")
    response = await client.get(url, params={"month": month})
    assert response.status_code == 422, response.text
    assert response.json()["error"]["field_errors"] == {"month": message}


async def test_an_earlier_month_is_whole_and_has_its_own_spending(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    last_day = PREVIOUS.replace(day=days_in_month(PREVIOUS))
    await record(
        session_factory,
        "ananya@example.com",
        (PREVIOUS, "food", 1_000),
        (last_day, "food", 500),
        (THIS, "food", 9_000),
    )
    body = ok(await client.get(URL, params={"month": month_key(PREVIOUS)}))
    assert body["month"]["date_to"] == last_day.isoformat()
    assert body["month"]["is_partial"] is False
    assert body["month"]["later_month"] == THIS.isoformat()
    assert body["spent_paise"] == 1_500_00


async def test_averages_for_the_add_dialog(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    first, last = whole_months_before(TODAY, 3)
    first = max(first, dt.date(2026, 9, 1))
    count = (last.year - first.year) * 12 + last.month - first.month + 1
    await record(
        session_factory,
        "ananya@example.com",
        (first, "food", 3_000 * count),
        (last, "food", 1),  # rounds away
        (THIS, "food", 50_000),  # this month does not count
        (last, "salary", 60_000),
    )
    averages = ok(await client.get(URL))["averages"]
    assert (averages["date_from"], averages["date_to"]) == (first.isoformat(), last.isoformat())
    by_id = {a["category_id"]: a["average_paise"] for a in averages["categories"]}
    assert by_id["food"] == 3_000_00
    assert by_id["rent"] == 0
    assert "salary" not in by_id
    assert len(by_id) == 10


async def test_vs_actual_by_month_and_by_category(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    ok(await client.put(OVERALL, json=OVERALL_BODY | {"amount": "10,000"}))
    ok(await client.put(category("food"), json={"amount": "4,000"}))
    ok(await client.put(category("shop"), json={"amount": "1,000"}))
    ok(await client.put(category("ent"), json={"amount": "2,000"}))
    await record(
        session_factory,
        "ananya@example.com",
        (PREVIOUS, "food", 12_000),
        (THIS, "food", 2_000),
        (THIS, "shop", 900),
    )
    body = ok(await client.get(VS_ACTUAL))
    months = body["months"]
    assert months[-1]["month"] == THIS.isoformat()
    assert months[0]["month"] == max(add_months(THIS, -5), dt.date(2026, 9, 1)).isoformat()
    assert [m["is_partial"] for m in months][:-1] == [False] * (len(months) - 1)
    assert months[-2]["spent_paise"] == 12_000_00
    assert months[-2]["overall"]["is_over"] is True
    assert months[-1]["overall"]["used_percent"] == 29
    # Most used first: shop 90%, food 50%, ent 0%.
    assert [c["category_id"] for c in body["categories"]] == ["shop", "food", "ent"]

    earlier = ok(await client.get(VS_ACTUAL, params={"month": month_key(PREVIOUS)}))
    assert earlier["months"][-1]["month"] == PREVIOUS.isoformat()
    assert [c["category_id"] for c in earlier["categories"]] == ["food", "shop", "ent"]


async def test_vs_actual_without_an_overall_budget(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    body = ok(await client.get(VS_ACTUAL))
    assert all(m["overall"] is None for m in body["months"])
    assert body["categories"] == []


async def test_never_shows_or_changes_another_users_budgets(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    ok(await client.put(OVERALL, json=OVERALL_BODY))
    ok(await client.put(PERIOD, json={"period": "weekly"}))
    ok(await client.put(category("food"), json={"amount": "5,000"}))
    await record(session_factory, "ananya@example.com", (THIS, "food", 3_000))

    await sign_in_as("Rohan Mehta")
    body = ok(await client.get(URL))
    assert body["settings"]["overall_amount_paise"] is None
    assert body["settings"]["category_period"] == "monthly"
    assert body["categories"] == []
    assert body["spent_paise"] == 0
    assert ok(await client.get(VS_ACTUAL))["categories"] == []
    assert (await client.delete(category("food"))).status_code == 404
    ok(await client.put(category("food"), json={"amount": "1"}))
    ok(await client.put(OVERALL, json=OVERALL_BODY | {"amount": "1"}))

    await sign_in_as("Ananya Iyer")
    body = ok(await client.get(URL))
    assert body["settings"]["overall_amount_paise"] == 40_000_00
    assert [c["amount_paise"] for c in body["categories"]] == [5_000_00]
    assert body["spent_paise"] == 3_000_00


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("GET", URL),
        ("GET", VS_ACTUAL),
        ("PUT", OVERALL),
        ("PUT", PERIOD),
        ("PUT", f"{URL}/categories/food"),
        ("DELETE", f"{URL}/categories/food"),
    ],
)
async def test_needs_a_session(client: AsyncClient, method: str, url: str) -> None:
    response = await client.request(method, url, json={"amount": "500"})
    assert response.status_code == 401
