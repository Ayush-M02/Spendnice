"""Reading and changing preferences, through the API."""

import pytest
from httpx import AsyncClient
from tests.support import SignInAs

from spendnice.modules.auth.deps import WRITES_PER_USER

URL = "/api/v1/preferences"
DEFAULTS = {
    "theme": "system",
    "alerts_enabled": True,
    "humour_enabled": True,
    "warn_threshold_pct": 80,
    "large_expense_alert": True,
    "large_expense_paise": 5_000_00,
    "email_monthly": True,
    "email_weekly": False,
    "email_product": False,
}
CHANGES = {
    "theme": "dark",
    "alerts_enabled": False,
    "humour_enabled": False,
    "warn_threshold_pct": 90,
    "large_expense_alert": False,
    "email_monthly": False,
    "email_weekly": True,
    "email_product": True,
}


async def test_starts_with_the_defaults(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    response = await client.get(URL)
    assert (response.status_code, response.json()) == (200, DEFAULTS)


@pytest.mark.parametrize("field", CHANGES)
async def test_each_preference_changes_on_its_own(
    client: AsyncClient, sign_in_as: SignInAs, field: str
) -> None:
    await sign_in_as("Ananya Iyer")
    expected = DEFAULTS | {field: CHANGES[field]}
    response = await client.patch(URL, json={field: CHANGES[field]})
    assert (response.status_code, response.json()) == (200, expected)
    assert (await client.get(URL)).json() == expected


async def test_the_app_shell_gets_the_theme(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    await client.patch(URL, json={"theme": "dark"})
    assert (await client.get("/api/v1/auth/me")).json()["theme"] == "dark"


async def test_an_empty_change_is_harmless(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    response = await client.patch(URL, json={})
    assert (response.status_code, response.json()) == (200, DEFAULTS)


@pytest.mark.parametrize(
    "body",
    [
        {"warn_threshold_pct": 75},
        {"theme": "sepia"},
        {"theme": None},
        {"alerts_enabled": None},
        {"large_expense_paise": 1},
        {"user_id": "00000000-0000-0000-0000-000000000000"},
    ],
)
async def test_refuses_values_that_are_not_on_offer(
    client: AsyncClient, sign_in_as: SignInAs, body: dict[str, object]
) -> None:
    await sign_in_as("Ananya Iyer")
    assert (await client.patch(URL, json=body)).status_code == 422
    assert (await client.get(URL)).json() == DEFAULTS


async def test_people_see_and_change_only_their_own_preferences(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    await client.patch(URL, json={"theme": "dark"})
    await sign_in_as("Ravi Kumar")
    assert (await client.get(URL)).json() == DEFAULTS
    await client.patch(URL, json={"theme": "light"})
    await sign_in_as("Ananya Iyer")
    assert (await client.get(URL)).json()["theme"] == "dark"


async def test_needs_a_session(client: AsyncClient) -> None:
    assert (await client.get(URL)).status_code == 401
    assert (await client.patch(URL, json={"theme": "dark"})).status_code == 401


async def test_limits_writes_per_user_across_modules(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    for n in range(WRITES_PER_USER.max_hits):
        path = URL if n % 2 else "/api/v1/profile"
        assert (await client.patch(path, json={})).status_code == 200
    assert (await client.patch(URL, json={})).status_code == 429
    assert (await client.get(URL)).status_code == 200
    await sign_in_as("Ravi Kumar")
    assert (await client.patch(URL, json={})).status_code == 200
