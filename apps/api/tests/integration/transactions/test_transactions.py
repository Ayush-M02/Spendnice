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
from spendnice.core.errors import FieldMessage
from spendnice.modules.auth import find_user_id
from spendnice.modules.transactions import has_transactions, purge_deleted_transactions
from spendnice.modules.transactions.models import Transaction

URL = "/api/v1/transactions"
LUNCH = {
    "type": "expense",
    "amount": "450",
    "category_id": "food",
    "date": "2026-12-11",
    "description": "Zomato",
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


async def descriptions(client: AsyncClient, **params: Any) -> list[str]:
    response = await client.get(URL, params=params)
    assert response.status_code == 200, response.text
    return [item["description"] for item in response.json()["items"]]


# Adding


async def test_adds_an_expense(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    body = await add(client, amount="1,50,000.50", description="  New   laptop ")
    # A large expense: alerts/test_alerts.py checks what is said about it.
    assert body.pop("large_expense")["amount_paise"] == 1_50_000_50
    assert body == {
        "id": body["id"],
        "date": "2026-12-11",
        "description": "New laptop",
        "type": "expense",
        "category_id": "food",
        "amount_paise": 1_50_000_50,
        "payment_method": "upi",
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
        (
            {"description": "   "},
            "description",
            FieldMessage.DESCRIPTION_MISSING,
        ),
        ({"description": "x" * 141}, "description", "Use 140 characters or fewer."),
        ({"description": "tab\there"}, "description", "Remove any special control characters."),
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
    for field in ("user_id", "source", "amount_paise"):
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
        await add(client, date=f"2026-11-{day:02d}", description=f"Day {day}")
    first = (await client.get(URL)).json()
    assert (first["total"], first["page"], first["page_size"]) == (12, 1, 10)
    assert [item["description"] for item in first["items"]][:2] == ["Day 12", "Day 11"]
    assert await descriptions(client, page=2) == ["Day 2", "Day 1"]
    assert await descriptions(client, page=3) == []


async def test_same_day_rows_keep_their_order_across_pages(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    for n in range(5):
        await add(client, description=f"Coffee {n}")
    pages = [await descriptions(client, page=page, page_size=2) for page in (1, 2, 3)]
    in_pages = [row for page in pages for row in page]
    assert in_pages == await descriptions(client, page_size=5)
    assert sorted(in_pages) == [f"Coffee {n}" for n in range(5)]


async def test_sorts_by_amount(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    for day, amount in ((1, "20"), (2, "300"), (3, "1")):
        await add(client, amount=amount, description=f"Spent {amount}", date=f"2026-12-0{day}")
    assert await descriptions(client, sort="largest") == ["Spent 300", "Spent 20", "Spent 1"]
    assert await descriptions(client, sort="smallest") == ["Spent 1", "Spent 20", "Spent 300"]
    assert await descriptions(client, sort="oldest") == ["Spent 20", "Spent 300", "Spent 1"]
    assert await descriptions(client) == ["Spent 1", "Spent 300", "Spent 20"]


async def test_searches_descriptions(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    await add(client, description="UPI/ZOMATO/412345678901/lunch")
    await add(client, description="Swiggy Instamart")
    await add(client, description="100% cotton shirt")
    assert await descriptions(client, q="zomato") == ["UPI/ZOMATO/412345678901/lunch"]
    assert await descriptions(client, q="  INSTA ") == ["Swiggy Instamart"]
    # % and _ are plain characters, not wildcards.
    assert await descriptions(client, q="100%") == ["100% cotton shirt"]
    assert await descriptions(client, q="%") == ["100% cotton shirt"]
    assert await descriptions(client, q="_") == []
    # A pasted reference number or a lone separator matches nothing, rather than everything.
    assert await descriptions(client, q="412345678901") == []
    assert await descriptions(client, q="/") == []


async def test_filters(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    await add(client, description="Lunch", date="2026-12-01")
    await add(client, description="Cab", category_id="trans", payment_method="cash")
    await add(client, description="Salary", type="income", category_id="salary", date="2026-12-10")
    assert await descriptions(client, type="income") == ["Salary"]
    assert await descriptions(client, category_id="trans") == ["Cab"]
    assert await descriptions(client, payment_method="cash") == ["Cab"]
    assert await descriptions(client, source="bank_upload") == []
    assert await descriptions(client, date_from="2026-12-01", date_to="2026-12-10") == [
        "Salary",
        "Lunch",
    ]


async def test_refuses_a_reversed_date_range(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    response = await client.get(URL, params={"date_from": "2026-12-10", "date_to": "2026-12-01"})
    assert response.status_code == 422
    messages = response.json()["error"]["field_errors"].values()
    assert "The start date must be on or before the end date." in messages


@pytest.mark.parametrize(
    "params", [{"page": 0}, {"page_size": 101}, {"sort": "random"}, {"user_id": "x"}]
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
    response = await client.patch(
        f"{URL}/{created['id']}", json={"amount": "500.25", "description": "Swiggy dinner"}
    )
    assert response.json() == created | {"amount_paise": 500_25, "description": "Swiggy dinner"}
    assert await descriptions(client, q="dinner") == ["Swiggy dinner"]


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


async def test_an_edit_checks_the_date(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    created = await add(client)
    tomorrow = (TODAY + dt.timedelta(days=1)).isoformat()
    response = await client.patch(f"{URL}/{created['id']}", json={"date": tomorrow})
    assert field_errors(response) == {"date": "Date can't be in the future."}


async def test_an_edit_refuses_nulls(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    created = await add(client)
    response = await client.patch(f"{URL}/{created['id']}", json={"description": None})
    assert "description" in field_errors(response)


# Deleting and restoring


async def test_delete_then_undo(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    created = await add(client)
    path = f"{URL}/{created['id']}"
    assert (await client.delete(path)).status_code == 204
    assert (await client.delete(path)).status_code == 204
    assert await descriptions(client) == []
    assert (await client.patch(path, json={"amount": "1"})).status_code == 404
    # Restoring returns the transaction, without the alerts its first save set off.
    details = {k: v for k, v in created.items() if k not in {"breaches", "large_expense"}}
    restored = await client.post(f"{path}/restore")
    assert (restored.status_code, restored.json()) == (200, details)
    assert (await client.post(f"{path}/restore")).json() == details
    assert await descriptions(client) == ["Zomato"]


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
    old = await add(client, description="Old")
    recent = await add(client, description="Recent")
    await add(client, description="Live")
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
    assert sorted(await descriptions(client)) == ["Live", "Recent"]


# Other people's transactions


async def test_another_person_cannot_see_or_touch_them(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    created = await add(client)
    await add(client, description="Brewhouse Café")
    await client.delete(f"{URL}/{(await add(client, description='Deleted'))['id']}")
    await sign_in_as("Rohan Mehta")
    path = f"{URL}/{created['id']}"
    assert await descriptions(client) == []
    assert await descriptions(client, q="zomato") == []
    assert (await client.patch(path, json={"amount": "1"})).status_code == 404
    assert (await client.delete(path)).status_code == 404
    assert (await client.post(f"{path}/restore")).status_code == 404
    assert (await client.get(f"{URL}/stats")).json() == {
        "transactions_recorded": 0,
        "months_tracked": 0,
    }
    for term in ("brewhouse", "deleted"):
        suggestions = await client.get(f"{URL}/suggestions", params={"q": term})
        assert suggestions.json() == []
    await sign_in_as("Ananya Iyer")
    assert sorted(await descriptions(client)) == ["Brewhouse Café", "Zomato"]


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


# Suggestions and stats


async def test_suggests_known_merchants(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    response = await client.get(f"{URL}/suggestions", params={"q": "zom"})
    assert response.json() == [{"description": "Zomato", "category_id": "food"}]


async def test_own_descriptions_come_first_with_their_last_category(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    await add(client, description="Swiggy", category_id="food", date="2026-12-01")
    await add(client, description="swiggy", category_id="groc", date="2026-12-05")
    response = await client.get(f"{URL}/suggestions", params={"q": "swig"})
    assert response.json() == [
        {"description": "swiggy", "category_id": "groc"},
        {"description": "Swiggy Instamart", "category_id": "groc"},
    ]


async def test_income_suggests_only_past_payers(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    await add(client, type="income", category_id="salary", description="Kestrel Labs")
    params = {"q": "k", "type": "income"}
    assert (await client.get(f"{URL}/suggestions", params=params)).json() == [
        {"description": "Kestrel Labs", "category_id": "salary"}
    ]
    params = {"q": "zomato", "type": "income"}
    assert (await client.get(f"{URL}/suggestions", params=params)).json() == []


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
    created = await add(client, description="Pharmacy for Mum", amount="1234.56")
    await client.patch(f"{URL}/{created['id']}", json={"description": "Clinic visit"})
    await client.get(URL, params={"q": "clinic"})
    await client.get(f"{URL}/suggestions", params={"q": "pharm"})
    text = json.dumps(log_lines())
    for secret in ("Pharmacy", "Mum", "Clinic", "clinic", "pharm", "1234.56", "123456"):
        assert secret not in text
