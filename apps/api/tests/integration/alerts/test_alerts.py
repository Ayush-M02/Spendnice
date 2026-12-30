"""Budget alerts through the API, and the alerts a transaction save sets off."""

import datetime as dt
from typing import Any

import pytest
from httpx import AsyncClient, Response
from tests.support import SignInAs

from spendnice.core.dates import add_months, days_in_month, today_for
from spendnice.core.db import SessionFactory
from spendnice.modules.auth import find_user_id
from spendnice.modules.budgets import repository
from spendnice.modules.budgets.domain.amount import BudgetPeriod
from spendnice.modules.budgets.domain.history import OverallChange

URL = "/api/v1/alerts"
TRANSACTIONS = "/api/v1/transactions"
PREFERENCES = "/api/v1/preferences"


class _India:
    timezone = "Asia/Kolkata"


TODAY = today_for(_India())
THIS = TODAY.replace(day=1)
PREVIOUS = add_months(THIS, -1)


def ok(response: Response, status: int = 200) -> dict[str, Any]:
    assert response.status_code == status, response.text
    body: dict[str, Any] = response.json()
    return body


def expense(rupees: str, category_id: str = "food", day: dt.date = THIS) -> dict[str, str]:
    return {
        "type": "expense",
        "amount": rupees,
        "category_id": category_id,
        "date": day.isoformat(),
        "payment_method": "upi",
    }


async def add(client: AsyncClient, body: dict[str, str]) -> dict[str, Any]:
    return ok(await client.post(TRANSACTIONS, json=body), 201)


async def set_budget(client: AsyncClient, category_id: str | None, rupees: str) -> None:
    if category_id is None:
        body = {"amount": rupees, "period": "monthly", "start_date": "2026-09-01"}
        ok(await client.put("/api/v1/budgets/overall", json=body))
    else:
        ok(await client.put(f"/api/v1/budgets/categories/{category_id}", json={"amount": rupees}))


async def test_no_budgets_no_alerts(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    assert ok(await client.get(URL)) == {
        "month": THIS.isoformat(),
        "alerts_enabled": True,
        "humour_enabled": True,
        "attention_count": 0,
        "alerts": [],
    }


async def test_each_budget_gets_an_alert_most_urgent_first(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    await set_budget(client, None, "1,00,000")
    await set_budget(client, "food", "5,000")
    await set_budget(client, "shop", "10,000")
    await set_budget(client, "ent", "1,000")
    await add(client, expense("5,600", "food"))
    await add(client, expense("850", "ent"))
    body = ok(await client.get(URL))
    assert [(a["category_id"], a["state"]) for a in body["alerts"]][:2] == [
        ("food", "over"),
        ("ent", "near"),
    ]
    # The rest are ok or pace, depending on the day of the month.
    assert {a["category_id"] for a in body["alerts"][2:]} == {None, "shop"}
    assert body["attention_count"] == sum(a["state"] != "ok" for a in body["alerts"])
    food = body["alerts"][0]
    assert food["serious"] == "Food & Dining is over budget by ₹600 (₹5,600 of ₹5,000)."
    assert food["humorous"] in {
        "Congratulations! You have officially crossed your Food & Dining budget, by ₹600.",
        "Your Food & Dining budget called. It would like a vacation. You're ₹600 over.",
    }
    assert (food["budget_paise"], food["spent_paise"], food["left_paise"]) == (
        5_000_00,
        5_600_00,
        -600_00,
    )
    assert (food["used_percent"], food["is_over"]) == (112, True)
    assert food["months_compared"] == len(
        [m for m in (add_months(THIS, -i) for i in (1, 2, 3)) if m >= dt.date(2026, 9, 1)]
    )
    # The same words on every read.
    again = ok(await client.get(URL))
    assert [a["humorous"] for a in again["alerts"]] == [a["humorous"] for a in body["alerts"]]


async def test_repeat_needs_two_earlier_months_over_their_own_budget(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    earlier = [m for m in (add_months(THIS, -2), PREVIOUS) if m >= dt.date(2026, 9, 1)]
    if len(earlier) < 2:
        pytest.skip("needs two whole months since Sep 2026")
    async with session_factory() as session, session.begin():
        user_id = await find_user_id(session, "ananya@example.com")
        assert user_id is not None
        await repository.save_overall(
            session,
            user_id,
            OverallChange(earlier[0], 1_000_00, BudgetPeriod.MONTHLY, earlier[0]),
        )
    for month in earlier:
        await add(client, expense("1,500", day=month))
    # Raising the budget today leaves the earlier months over their own ₹1,000.
    await set_budget(client, None, "2,000")
    await add(client, expense("1,700", day=THIS))
    overall = ok(await client.get(URL))["alerts"][0]
    assert (overall["category_id"], overall["state"], overall["months_over"]) == (
        None,
        "repeat",
        2,
    )
    assert overall["serious"].startswith("Overall has gone over budget in 2 of the last 3 months.")
    # Already repeat at 85%, going over is still reported.
    crossed = await add(client, expense("400", day=THIS))
    assert [(b["category_id"], b["state"], b["title"]) for b in crossed["breaches"]] == [
        (None, "repeat", "You just crossed your overall budget")
    ]


async def test_a_closed_month_that_ended_near_is_a_close_call(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    async with session_factory() as session, session.begin():
        user_id = await find_user_id(session, "ananya@example.com")
        assert user_id is not None
        await repository.save_category_budget(
            session, user_id, "groc", effective_on=PREVIOUS, amount=6_000_00
        )
    await add(client, expense("5,700", "groc", PREVIOUS))
    body = ok(await client.get(URL, params={"month": PREVIOUS.strftime("%Y-%m")}))
    groceries = body["alerts"][0]
    assert (groceries["state"], groceries["closed_near_miss"]) == ("near", True)
    assert groceries["humorous"] == "Close call! Groceries finished the month at 95% of its budget."
    assert groceries["serious"] == "Groceries closed the month at 95% of budget (₹5,700 of ₹6,000)."


async def test_alerts_off_shows_none(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    await set_budget(client, "food", "500")
    await add(client, expense("600"))
    ok(await client.patch(PREFERENCES, json={"alerts_enabled": False}))
    body = ok(await client.get(URL))
    assert (body["alerts_enabled"], body["attention_count"], body["alerts"]) == (False, 0, [])


@pytest.mark.parametrize(("threshold", "state"), [(70, "near"), (80, "near"), (90, "ok")])
async def test_the_warning_threshold(
    client: AsyncClient, sign_in_as: SignInAs, threshold: int, state: str
) -> None:
    await sign_in_as("Ananya Iyer")
    ok(await client.patch(PREFERENCES, json={"warn_threshold_pct": threshold}))
    await set_budget(client, None, "10,000")
    await add(client, expense("8,500"))
    assert ok(await client.get(URL))["alerts"][0]["state"] == state


async def test_saving_an_expense_reports_the_budget_it_crossed(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    await set_budget(client, None, "1,00,000")
    await set_budget(client, "food", "5,000")
    first = await add(client, expense("3,000"))
    assert (first["breaches"], first["large_expense"]) == ([], None)
    near = await add(client, expense("1,200"))
    assert [(b["category_id"], b["state"], b["title"]) for b in near["breaches"]] == [
        ("food", "near", "Food & Dining budget at 84%")
    ]
    left = days_in_month(TODAY) - TODAY.day
    days = "1 day" if left == 1 else f"{left} days"
    assert near["breaches"][0]["message"] in {
        f"Your Food & Dining budget is 84% gone with {days} still to go."
        " Your wallet is asking for a little breathing space.",
        "Easy there. Food & Dining has used 84% of its budget and the month isn't over yet.",
        # On the last day of the month, `near` is a close call.
        "Close call! Food & Dining finished the month at 84% of its budget.",
    }
    # Still near: nothing new to report.
    assert (await add(client, expense("100")))["breaches"] == []
    over = await add(client, expense("1,000"))
    assert [(b["category_id"], b["state"], b["title"]) for b in over["breaches"]] == [
        ("food", "over", "Food & Dining just crossed its budget")
    ]


async def test_the_serious_tone_and_the_overall_budget(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    ok(await client.patch(PREFERENCES, json={"humour_enabled": False}))
    await set_budget(client, None, "1,000")
    saved = await add(client, expense("1,200", "shop"))
    assert saved["breaches"] == [
        {
            "category_id": None,
            "state": "over",
            "used_percent": 120,
            "title": "You just crossed your overall budget",
            "message": "Overall is over budget by ₹200 (₹1,200 of ₹1,000).",
        }
    ]


async def test_edits_that_add_spending_report_breaches(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    await set_budget(client, "food", "1,000")
    lunch = await add(client, expense("900", "shop"))
    salary = ok(
        await client.post(
            TRANSACTIONS,
            json=expense("2,000") | {"type": "income", "category_id": "salary"},
        ),
        201,
    )
    # Moving ₹900 into Food & Dining takes it to 90%.
    moved = ok(await client.patch(f"{TRANSACTIONS}/{lunch['id']}", json={"category_id": "food"}))
    assert [b["state"] for b in moved["breaches"]] == ["near"]
    lowered_first = ok(await client.patch(f"{TRANSACTIONS}/{lunch['id']}", json={"amount": "100"}))
    assert lowered_first["breaches"] == []
    raised = ok(await client.patch(f"{TRANSACTIONS}/{lunch['id']}", json={"amount": "900"}))
    assert [b["state"] for b in raised["breaches"]] == ["near"]
    became_expense = ok(
        await client.patch(
            f"{TRANSACTIONS}/{salary['id']}",
            # Income has no payment method, so an expense made from it is given one.
            json={"type": "expense", "category_id": "food", "payment_method": "upi"},
        )
    )
    assert [b["state"] for b in became_expense["breaches"]] == ["over"]
    # Lowering spending reports nothing.
    lowered = ok(await client.patch(f"{TRANSACTIONS}/{salary['id']}", json={"amount": "1"}))
    assert lowered["breaches"] == []


async def test_a_backdated_expense_does_not_report_this_months_budgets(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    await set_budget(client, "food", "1,000")
    saved = await add(client, expense("1,200", day=PREVIOUS))
    assert saved["breaches"] == []
    # Moving it into this month does.
    moved = ok(await client.patch(f"{TRANSACTIONS}/{saved['id']}", json={"date": THIS.isoformat()}))
    assert [b["state"] for b in moved["breaches"]] == ["over"]


async def test_restoring_a_deleted_expense_reports_nothing(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    await set_budget(client, "food", "1,000")
    saved = await add(client, expense("1,200"))
    assert [b["state"] for b in saved["breaches"]] == ["over"]
    assert (await client.delete(f"{TRANSACTIONS}/{saved['id']}")).status_code == 204
    restored = ok(await client.post(f"{TRANSACTIONS}/{saved['id']}/restore"))
    assert "breaches" not in restored


async def test_alerts_off_reports_no_breaches(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    ok(await client.patch(PREFERENCES, json={"alerts_enabled": False}))
    await set_budget(client, "food", "1,000")
    assert (await add(client, expense("1,200")))["breaches"] == []


async def test_a_large_expense(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    saved = await add(client, expense("5,000", "shop"))
    assert saved["large_expense"] == {
        "amount_paise": 5_000_00,
        "threshold_paise": 5_000_00,
        "title": "Large expense: ₹5,000",
        "message": "₹5,000 on Shopping. You asked to hear about any single expense of ₹5,000"
        " or more.",
    }
    assert (await add(client, expense("4,999.99", "shop")))["large_expense"] is None
    small = await add(client, expense("100", "shop"))
    edited = ok(await client.patch(f"{TRANSACTIONS}/{small['id']}", json={"amount": "6,000"}))
    assert edited["large_expense"]["amount_paise"] == 6_000_00
    again = ok(await client.patch(f"{TRANSACTIONS}/{small['id']}", json={"amount": "7,000"}))
    assert again["large_expense"] is None
    income = ok(
        await client.post(
            TRANSACTIONS, json=expense("50,000") | {"type": "income", "category_id": "salary"}
        ),
        201,
    )
    assert income["large_expense"] is None
    ok(await client.patch(PREFERENCES, json={"large_expense_alert": False}))
    assert (await add(client, expense("9,000", "shop")))["large_expense"] is None


async def test_never_shows_another_users_alerts(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    await set_budget(client, "food", "1,000")
    await add(client, expense("1,200"))
    await sign_in_as("Rohan Mehta")
    assert ok(await client.get(URL))["alerts"] == []
    await set_budget(client, "food", "1,000")
    # Ananya's spending is not Rohan's.
    assert ok(await client.get(URL))["alerts"][0]["spent_paise"] == 0
    assert (await add(client, expense("100")))["breaches"] == []


@pytest.mark.parametrize(
    ("month", "message"),
    [
        (add_months(TODAY, 1).strftime("%Y-%m"), "Date can't be in the future."),
        ("2026-08", "Date is too far back."),
        ("nope", "Pick a date."),
    ],
)
async def test_refuses_months_that_cannot_be_shown(
    client: AsyncClient, sign_in_as: SignInAs, month: str, message: str
) -> None:
    await sign_in_as("Ananya Iyer")
    response = await client.get(URL, params={"month": month})
    assert response.status_code == 422, response.text
    assert response.json()["error"]["field_errors"] == {"month": message}


async def test_needs_a_session(client: AsyncClient) -> None:
    assert (await client.get(URL)).status_code == 401
