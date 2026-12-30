"""Adding, finding, changing, deleting and restoring transactions, through the API."""

import datetime as dt
import json
from dataclasses import dataclass
from typing import Any

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from tests.support import ReadLogs, SignInAs

from spendnice.core.dates import today_for, utc_now
from spendnice.core.db import SessionFactory
from spendnice.modules.auth import find_user_id
from spendnice.modules.transactions import has_transactions, purge_deleted_transactions
from spendnice.modules.transactions.models import PaymentMethod, Transaction

URL = "/api/v1/transactions"
LUNCH = {
    "type": "expense",
    "amount": "450",
    "category_id": "food",
    "date": "2026-12-11",
    "payment_method": "upi",
}


@dataclass
class _India:
    timezone: str = "Asia/Kolkata"


TODAY = today_for(_India())


async def add(client: AsyncClient, **changes: Any) -> dict[str, Any]:
    response = await client.post(URL, json=LUNCH | changes)
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def field_errors(response: Response) -> dict[str, str]:
    assert response.status_code == 422, response.text
    errors: dict[str, str] = response.json()["error"]["field_errors"]
    return errors


async def amounts(client: AsyncClient, **params: Any) -> list[int]:
    """The listed transactions' amounts in paise, which the tests keep apart to tell rows apart."""
    response = await client.get(URL, params=params)
    assert response.status_code == 200, response.text
    return [item["amount_paise"] for item in response.json()["items"]]


# Adding


async def test_adds_an_expense(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    body = await add(client, amount="1,50,000.50")
    # A large expense: alerts/test_alerts.py checks what is said about it.
    assert body.pop("large_expense")["amount_paise"] == 1_50_000_50
    assert body == {
        "id": body["id"],
        "date": "2026-12-11",
        "type": "expense",
        "category_id": "food",
        "amount_paise": 1_50_000_50,
        "payment_method": "upi",
        "other_name": None,
        "source": "manual",
        "attachment": None,
        "breaches": [],
    }


async def test_defaults_to_an_upi_expense(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    body = {k: v for k, v in LUNCH.items() if k not in {"type", "payment_method"}}
    response = await client.post(URL, json=body)
    assert (response.json()["type"], response.json()["payment_method"]) == ("expense", "upi")


async def test_adds_income(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    body = await add(client, type="income", category_id="salary", amount="60000")
    assert (body["type"], body["amount_paise"]) == ("income", 60_000_00)
    # Income has no payment method, even when one is sent.
    assert body["payment_method"] is None


async def test_others_take_a_name_of_their_own(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    gift = await add(client, category_id="oth", other_name="  Birthday gift  ")
    assert gift["other_name"] == "Birthday gift"
    bonus = await add(client, type="income", category_id="oinc", other_name="Diwali bonus")
    assert bonus["other_name"] == "Diwali bonus"
    assert (await add(client, category_id="oth", other_name="   "))["other_name"] is None
    listed = (await client.get(URL, params={"category_id": "oth"})).json()["items"]
    assert {item["other_name"] for item in listed} == {"Birthday gift", None}


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"other_name": "Lunch"}, "Only Others and Other income take a name."),
        ({"category_id": "oth", "other_name": "x" * 41}, "Use 40 characters or fewer."),
        (
            {"category_id": "oth", "other_name": "Gift\u0007"},
            "Remove any special control characters.",
        ),
    ],
)
async def test_refuses_a_bad_name(
    client: AsyncClient, sign_in_as: SignInAs, changes: dict[str, str], message: str
) -> None:
    await sign_in_as("Ananya Iyer")
    response = await client.post(URL, json=LUNCH | changes)
    assert field_errors(response) == {"other_name": message}


@pytest.mark.parametrize(
    ("changes", "field", "message"),
    [
        ({"amount": ""}, "amount", "Enter an amount."),
        ({"amount": "0"}, "amount", "Amount must be more than ₹0."),
        ({"amount": "0.00"}, "amount", "Amount must be more than ₹0."),
        ({"amount": "-5"}, "amount", "Enter an amount like 450 or 450.50."),
        ({"amount": "4.505"}, "amount", "Enter an amount like 450 or 450.50."),
        ({"amount": "lots"}, "amount", "Enter an amount like 450 or 450.50."),
        ({"amount": 450}, "amount", "Enter an amount like 450 or 450.50."),
        ({"amount": "1,00,00,000.01"}, "amount", "That looks too large. Check the amount."),
        ({"category_id": "salary"}, "category_id", "Choose a category."),
        ({"category_id": "nope"}, "category_id", "Choose a category."),
        ({"category_id": ""}, "category_id", "Choose a category."),
        ({"date": "2026-08-31"}, "date", "Date is too far back."),
        ({"date": ""}, "date", "Pick a date."),
        ({"date": None}, "date", "Pick a date."),
    ],
)
async def test_refuses_bad_input_with_the_spec_copy(
    client: AsyncClient,
    sign_in_as: SignInAs,
    changes: dict[str, Any],
    field: str,
    message: str,
) -> None:
    await sign_in_as("Ananya Iyer")
    assert field_errors(await client.post(URL, json=LUNCH | changes)) == {field: message}


async def test_the_biggest_amount_is_allowed(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    assert (await add(client, amount="1,00,00,000"))["amount_paise"] == 1_00_00_000_00


async def test_refuses_a_date_after_today_in_india(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    assert (await add(client, date=TODAY.isoformat()))["date"] == TODAY.isoformat()
    tomorrow = (TODAY + dt.timedelta(days=1)).isoformat()
    response = await client.post(URL, json=LUNCH | {"date": tomorrow})
    assert field_errors(response) == {"date": "Date can't be in the future."}


async def test_manual_entry_cannot_add_a_transfer(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    response = await client.post(URL, json=LUNCH | {"type": "transfer", "category_id": "xself"})
    assert "type" in field_errors(response)


async def test_refuses_fields_it_does_not_know(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    # Descriptions are gone: a client that still sends one is told so.
    for field in ("user_id", "source", "amount_paise", "description"):
        response = await client.post(URL, json=LUNCH | {field: "x"})
        assert field in field_errors(response)


async def test_the_database_refuses_a_category_of_another_type(
    sign_in_as: SignInAs, client: AsyncClient, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    body = await add(client)
    async with session_factory() as session:
        with pytest.raises(IntegrityError):
            async with session.begin():
                await session.execute(
                    update(Transaction)
                    .where(Transaction.id == body["id"])
                    .values(category_id="salary")
                )


# Finding


async def test_lists_newest_first_ten_at_a_time(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    for day in range(1, 13):
        await add(client, date=f"2026-11-{day:02d}", amount=str(day))
    first = (await client.get(URL)).json()
    assert (first["total"], first["page"], first["page_size"]) == (12, 1, 10)
    assert [item["amount_paise"] for item in first["items"]][:2] == [12_00, 11_00]
    assert await amounts(client, page=2) == [2_00, 1_00]
    assert await amounts(client, page=3) == []


async def test_same_day_rows_keep_their_order_across_pages(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    # The same amount too, so only the tiebreak orders them.
    ids = {(await add(client))["id"] for _ in range(5)}
    pages = [
        (await client.get(URL, params={"page": page, "page_size": 2})).json()["items"]
        for page in (1, 2, 3)
    ]
    in_pages = [row["id"] for page in pages for row in page]
    everything = (await client.get(URL, params={"page_size": 5})).json()["items"]
    assert in_pages == [row["id"] for row in everything]
    assert set(in_pages) == ids


async def test_sorts_by_amount(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    for day, amount in ((1, "20"), (2, "300"), (3, "1")):
        await add(client, amount=amount, date=f"2026-12-0{day}")
    assert await amounts(client, sort="largest") == [300_00, 20_00, 1_00]
    assert await amounts(client, sort="smallest") == [1_00, 20_00, 300_00]
    assert await amounts(client, sort="oldest") == [20_00, 300_00, 1_00]
    assert await amounts(client) == [1_00, 300_00, 20_00]


async def test_filters(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    await add(client, amount="1", date="2026-12-01")
    await add(client, amount="2", category_id="trans", payment_method="cash")
    await add(client, amount="3", type="income", category_id="salary", date="2026-12-10")
    assert await amounts(client, type="income") == [3_00]
    assert await amounts(client, category_id="trans") == [2_00]
    assert await amounts(client, payment_method="cash") == [2_00]
    assert await amounts(client, source="bank_upload") == []
    assert await amounts(client, date_from="2026-12-01", date_to="2026-12-10") == [3_00, 1_00]


async def test_refuses_a_reversed_date_range(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    response = await client.get(URL, params={"date_from": "2026-12-10", "date_to": "2026-12-01"})
    assert response.status_code == 422
    messages = response.json()["error"]["field_errors"].values()
    assert "The start date must be on or before the end date." in messages


@pytest.mark.parametrize(
    "params",
    [{"page": 0}, {"page_size": 101}, {"sort": "random"}, {"user_id": "x"}, {"q": "zomato"}],
)
async def test_refuses_bad_list_options(
    client: AsyncClient, sign_in_as: SignInAs, params: dict[str, Any]
) -> None:
    await sign_in_as("Ananya Iyer")
    assert (await client.get(URL, params=params)).status_code == 422


# Changing


async def test_changes_only_what_is_sent(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    created = await add(client)
    response = await client.patch(f"{URL}/{created['id']}", json={"amount": "500.25"})
    assert response.json() == created | {"amount_paise": 500_25}
    assert await amounts(client) == [500_25]


async def test_an_edit_can_make_a_transfer(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    created = await add(client)
    response = await client.patch(
        f"{URL}/{created['id']}", json={"type": "transfer", "category_id": "xself"}
    )
    assert (response.json()["type"], response.json()["category_id"]) == ("transfer", "xself")


async def test_changing_the_type_needs_a_matching_category(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    created = await add(client)
    path = f"{URL}/{created['id']}"
    assert field_errors(await client.patch(path, json={"type": "income"})) == {
        "category_id": "Choose a category."
    }
    assert field_errors(await client.patch(path, json={"category_id": "salary"})) == {
        "category_id": "Choose a category."
    }


async def test_an_edit_to_income_drops_the_payment_method(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    created = await add(client, payment_method="cash")
    path = f"{URL}/{created['id']}"
    response = await client.patch(
        path, json={"type": "income", "category_id": "salary", "payment_method": "cash"}
    )
    assert response.json()["payment_method"] is None
    # Back to an expense, it needs one again.
    assert field_errors(
        await client.patch(path, json={"type": "expense", "category_id": "food"})
    ) == {"payment_method": "Choose a payment method."}
    response = await client.patch(
        path, json={"type": "expense", "category_id": "food", "payment_method": "upi"}
    )
    assert response.json()["payment_method"] == "upi"


async def test_an_edit_keeps_or_drops_the_name(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    created = await add(client, category_id="oth", other_name="Gift")
    path = f"{URL}/{created['id']}"
    assert (await client.patch(path, json={"amount": "500"})).json()["other_name"] == "Gift"
    renamed = await client.patch(path, json={"other_name": "Wedding gift"})
    assert renamed.json()["other_name"] == "Wedding gift"
    # Moving to a category without names drops it.
    moved = await client.patch(path, json={"category_id": "food"})
    assert moved.json()["other_name"] is None
    assert field_errors(await client.patch(path, json={"other_name": "Lunch"})) == {
        "other_name": "Only Others and Other income take a name."
    }


async def test_the_database_keeps_income_without_a_method(
    session_factory: SessionFactory, client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    created = await add(client, type="income", category_id="salary")
    async with session_factory() as session:
        with pytest.raises(IntegrityError):
            async with session.begin():
                await session.execute(
                    update(Transaction)
                    .where(Transaction.id == created["id"])
                    .values(payment_method=PaymentMethod.UPI)
                )


async def test_an_edit_checks_the_date(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    created = await add(client)
    tomorrow = (TODAY + dt.timedelta(days=1)).isoformat()
    response = await client.patch(f"{URL}/{created['id']}", json={"date": tomorrow})
    assert field_errors(response) == {"date": "Date can't be in the future."}


async def test_an_edit_refuses_nulls(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    created = await add(client)
    response = await client.patch(f"{URL}/{created['id']}", json={"amount": None})
    assert "amount" in field_errors(response)
    response = await client.patch(f"{URL}/{created['id']}", json={"description": "Lunch"})
    assert "description" in field_errors(response)


# Deleting and restoring


async def test_delete_then_undo(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    created = await add(client)
    path = f"{URL}/{created['id']}"
    assert (await client.delete(path)).status_code == 204
    assert (await client.delete(path)).status_code == 204
    assert await amounts(client) == []
    assert (await client.patch(path, json={"amount": "1"})).status_code == 404
    # Restoring returns the transaction, without the alerts its first save set off.
    details = {k: v for k, v in created.items() if k not in {"breaches", "large_expense"}}
    restored = await client.post(f"{path}/restore")
    assert (restored.status_code, restored.json()) == (200, details)
    assert (await client.post(f"{path}/restore")).json() == details
    assert await amounts(client) == [450_00]


async def test_unknown_ids_are_not_found(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    path = f"{URL}/7d0b2f3e-8c1a-4e57-9b8e-1f2a3b4c5d6e"
    assert (await client.patch(path, json={"amount": "1"})).status_code == 404
    assert (await client.delete(path)).status_code == 404
    assert (await client.post(f"{path}/restore")).status_code == 404
    assert (await client.delete(f"{URL}/not-a-uuid")).status_code == 422


async def test_purges_rows_deleted_over_30_days_ago(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    old = await add(client, amount="1")
    recent = await add(client, amount="2")
    await add(client, amount="3")
    now = utc_now()
    async with session_factory() as session, session.begin():
        for row, age in ((old, 31), (recent, 29)):
            await session.execute(
                update(Transaction)
                .where(Transaction.id == row["id"])
                .values(deleted_at=now - dt.timedelta(days=age))
            )
    storage = client._transport.app.state.storage  # type: ignore[attr-defined]
    assert await purge_deleted_transactions(session_factory, storage, now=now) == 1
    assert (await client.post(f"{URL}/{old['id']}/restore")).status_code == 404
    assert (await client.post(f"{URL}/{recent['id']}/restore")).status_code == 200
    assert sorted(await amounts(client)) == [2_00, 3_00]


# Other people's transactions


async def test_another_person_cannot_see_or_touch_them(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    created = await add(client)
    await add(client, amount="2")
    await client.delete(f"{URL}/{(await add(client, amount='3'))['id']}")
    await sign_in_as("Rohan Mehta")
    path = f"{URL}/{created['id']}"
    assert await amounts(client) == []
    assert (await client.patch(path, json={"amount": "1"})).status_code == 404
    assert (await client.delete(path)).status_code == 404
    assert (await client.post(f"{path}/restore")).status_code == 404
    assert (await client.get(f"{URL}/stats")).json() == {
        "transactions_recorded": 0,
        "months_tracked": 0,
    }
    await sign_in_as("Ananya Iyer")
    assert sorted(await amounts(client)) == [2_00, 450_00]


async def test_has_transactions_looks_only_at_that_person(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Rohan Mehta")
    await sign_in_as("Ananya Iyer")
    await add(client)
    async with session_factory() as session, session.begin():
        ananya = await find_user_id(session, "ananya@example.com")
        rohan = await find_user_id(session, "rohan@example.com")
        assert ananya
        assert rohan
        assert await has_transactions(session, ananya)
        assert not await has_transactions(session, rohan)


async def test_needs_a_session(client: AsyncClient) -> None:
    assert (await client.get(URL)).status_code == 401
    assert (await client.post(URL, json=LUNCH)).status_code == 401
    assert (await client.get(f"{URL}/stats")).status_code == 401


# Stats


async def test_counts_transactions_and_months(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    for day in ("2026-10-03", "2026-10-20", "2026-12-01"):
        await add(client, date=day)
    deleted = await add(client, date="2026-11-05")
    await client.delete(f"{URL}/{deleted['id']}")
    assert (await client.get(f"{URL}/stats")).json() == {
        "transactions_recorded": 3,
        "months_tracked": 2,
    }


async def test_logs_nothing_personal(
    client: AsyncClient, sign_in_as: SignInAs, log_lines: ReadLogs
) -> None:
    await sign_in_as("Ananya Iyer")
    log_lines()
    created = await add(client, amount="1234.56")
    await client.patch(f"{URL}/{created['id']}", json={"amount": "6543.21"})
    text = json.dumps(log_lines())
    for secret in ("1234.56", "123456", "6543.21", "654321"):
        assert secret not in text
