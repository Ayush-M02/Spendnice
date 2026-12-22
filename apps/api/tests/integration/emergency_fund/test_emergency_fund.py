"""The emergency fund calculator, through the API."""

import datetime as dt
from typing import Any

import pytest
from httpx import AsyncClient, Response
from tests.support import SignInAs

from spendnice.core.dates import today_for
from spendnice.core.db import SessionFactory
from spendnice.modules.auth import find_user_id
from spendnice.modules.categories import CATEGORIES_BY_ID
from spendnice.modules.emergency_fund.domain.essentials import last_full_months
from spendnice.modules.transactions import (
    NewTransaction,
    PaymentMethod,
    Source,
    record_transactions,
)

URL = "/api/v1/emergency-fund"
SUGGESTED = f"{URL}/suggested-essentials"
EXAMPLE = {
    "essentials": "25,000",
    "target_months": 6,
    "current_savings": "50000",
    "monthly_contribution": "5,000.00",
}


class _India:
    timezone = "Asia/Kolkata"


TODAY = today_for(_India())
FIRST, LAST = last_full_months(TODAY)


def ok(response: Response) -> dict[str, Any]:
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


async def test_shows_the_defaults_until_first_saved(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    assert ok(await client.get(URL)) == {
        "essentials_paise": 0,
        "target_months": 6,
        "current_savings_paise": 0,
        "monthly_contribution_paise": 0,
        "result": {
            "target_paise": 0,
            "coverage_tenths": 0,
            "still_needed_paise": 0,
            "months_to_goal": 0,
            "goal": "never",
            "goal_month": None,
            "status": "below_3_months",
        },
    }


async def test_saves_the_inputs_and_returns_the_result(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    saved = ok(await client.put(URL, json=EXAMPLE))
    goal_year, goal_month = divmod(TODAY.month - 1 + 20, 12)
    assert saved == {
        "essentials_paise": 25_000_00,
        "target_months": 6,
        "current_savings_paise": 50_000_00,
        "monthly_contribution_paise": 5_000_00,
        "result": {
            "target_paise": 1_50_000_00,
            "coverage_tenths": 20,
            "still_needed_paise": 1_00_000_00,
            "months_to_goal": 20,
            "goal": "month",
            "goal_month": dt.date(TODAY.year + goal_year, goal_month + 1, 1).isoformat(),
            "status": "below_3_months",
        },
    }
    assert ok(await client.get(URL)) == saved
    changed = ok(await client.put(URL, json=EXAMPLE | {"target_months": 3, "current_savings": "0"}))
    assert (changed["target_months"], changed["current_savings_paise"]) == (3, 0)
    assert ok(await client.get(URL)) == changed


@pytest.mark.parametrize(
    ("changes", "field", "message"),
    [
        ({"essentials": ""}, "essentials", "Enter an amount."),
        ({"essentials": "-1"}, "essentials", "Enter an amount like 450 or 450.50."),
        ({"current_savings": 50000}, "current_savings", "Enter an amount like 450 or 450.50."),
        (
            {"monthly_contribution": "10,00,00,000.01"},
            "monthly_contribution",
            "That looks too large. Check the amount.",
        ),
    ],
)
async def test_refuses_bad_amounts_with_the_spec_copy(
    client: AsyncClient, sign_in_as: SignInAs, changes: dict[str, Any], field: str, message: str
) -> None:
    await sign_in_as("Ananya Iyer")
    response = await client.put(URL, json=EXAMPLE | changes)
    assert response.status_code == 422, response.text
    assert response.json()["error"]["field_errors"] == {field: message}


@pytest.mark.parametrize(
    "body",
    [
        EXAMPLE | {"target_months": 4},
        EXAMPLE | {"target_months": "6"},
        {k: v for k, v in EXAMPLE.items() if k != "essentials"},
        EXAMPLE | {"user_id": "someone"},
    ],
)
async def test_refuses_other_shapes(
    client: AsyncClient, sign_in_as: SignInAs, body: dict[str, Any]
) -> None:
    await sign_in_as("Ananya Iyer")
    assert (await client.put(URL, json=body)).status_code == 422


async def test_zero_and_the_largest_amounts_are_allowed(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    body = EXAMPLE | {"essentials": "10,00,00,000", "current_savings": "0"}
    saved = ok(await client.put(URL, json=body))
    assert saved["result"]["target_paise"] == 6 * 10_00_00_000_00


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


async def test_suggests_the_average_of_essential_spending(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    await record(
        session_factory,
        "ananya@example.com",
        (FIRST, "rent", 36_000),
        (LAST, "groc", 9_000),
        (LAST, "util", 750),
        # Not essential, or outside the three months.
        (LAST, "food", 5_000),
        (LAST, "xcard", 5_000),
        (LAST + dt.timedelta(days=1), "rent", 12_000),
    )
    # (36,000 + 9,000 + 750) / 3 = 15,250, which rounds up to 15,500.
    assert ok(await client.get(SUGGESTED)) == {
        "essentials_paise": 15_500_00,
        "date_from": FIRST.isoformat(),
        "date_to": LAST.isoformat(),
    }


async def test_suggests_nothing_without_spending(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    assert ok(await client.get(SUGGESTED))["essentials_paise"] == 0


async def test_never_shows_another_users_fund(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    ok(await client.put(URL, json=EXAMPLE))
    await record(session_factory, "ananya@example.com", (LAST, "rent", 36_000))
    await sign_in_as("Rohan Mehta")
    assert ok(await client.get(URL))["essentials_paise"] == 0
    assert ok(await client.get(SUGGESTED))["essentials_paise"] == 0
    ok(await client.put(URL, json=EXAMPLE | {"essentials": "1"}))
    await sign_in_as("Ananya Iyer")
    assert ok(await client.get(URL))["essentials_paise"] == 25_000_00


@pytest.mark.parametrize(("method", "url"), [("GET", URL), ("PUT", URL), ("GET", SUGGESTED)])
async def test_needs_a_session(client: AsyncClient, method: str, url: str) -> None:
    response = await client.request(method, url, json=EXAMPLE)
    assert response.status_code == 401
