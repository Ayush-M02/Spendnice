"""The category list, through the API and in the database."""

from dataclasses import asdict

from httpx import AsyncClient
from sqlalchemy import select
from tests.support import SignInAs

from spendnice.core.db import SessionFactory
from spendnice.modules.categories import CATEGORIES, CategoryRow

URL = "/api/v1/categories"


async def test_lists_every_category_in_registry_order(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    response = await client.get(URL)
    assert response.status_code == 200
    expected = [
        {key: value for key, value in asdict(category).items() if key != "sort_order"}
        | {"takes_name": category.id in {"oth", "oinc"}}
        for category in CATEGORIES
    ]
    assert response.json() == expected
    assert response.json()[0] == {
        "id": "rent",
        "name": "Rent & Housing",
        "type": "expense",
        "color_token": "cat-rent",
        "icon": "house",
        "is_essential": True,
        "takes_name": False,
    }


async def test_needs_a_session(client: AsyncClient) -> None:
    assert (await client.get(URL)).status_code == 401


async def test_the_migration_filled_the_table_from_the_registry(
    session_factory: SessionFactory,
) -> None:
    async with session_factory() as session:
        rows = (await session.scalars(select(CategoryRow).order_by(CategoryRow.sort_order))).all()
    assert [
        (r.id, r.type, r.name, r.color_token, r.icon, r.is_essential, r.sort_order) for r in rows
    ] == [
        (c.id, c.type, c.name, c.color_token, c.icon, c.is_essential, c.sort_order)
        for c in CATEGORIES
    ]
