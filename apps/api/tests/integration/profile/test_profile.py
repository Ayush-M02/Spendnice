"""Reading and editing the profile, through the API."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from tests.support import ReadLogs, SignInAs

URL = "/api/v1/profile"
NEW_PROFILE = {
    "full_name": "Ananya Iyer",
    "phone": None,
    "city": None,
    "household_type": None,
    "timezone": "Asia/Kolkata",
    "photo_url": None,
}


async def test_a_new_profile_holds_only_the_name(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    response = await client.get(URL)
    body = response.json()
    assert body.pop("member_since") == datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
    assert (response.status_code, body) == (200, NEW_PROFILE)


async def test_changes_only_the_fields_that_are_sent(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    response = await client.patch(
        URL,
        json={"phone": "+91 98765-43210", "city": " Bengaluru ", "household_type": "freelancer"},
    )
    assert response.status_code == 200
    saved = {"phone": "9876543210", "city": "Bengaluru", "household_type": "freelancer"}
    assert response.json().items() >= (NEW_PROFILE | saved).items()
    await client.patch(URL, json={"full_name": "Ananya I"})
    body = (await client.get(URL)).json()
    assert body.items() >= (saved | {"full_name": "Ananya I"}).items()
    assert (await client.get("/api/v1/auth/me")).json()["full_name"] == "Ananya I"


@pytest.mark.parametrize("empty", [None, "", "  "])
async def test_optional_fields_can_be_cleared(
    client: AsyncClient, sign_in_as: SignInAs, empty: str | None
) -> None:
    await sign_in_as("Ananya Iyer")
    await client.patch(URL, json={"phone": "9876543210", "city": "Bengaluru"})
    body = (await client.patch(URL, json={"phone": empty, "city": empty})).json()
    assert (body["phone"], body["city"]) == (None, None)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("phone", "12345", "Use a 10-digit Indian mobile number."),
        ("phone", "5876543210", "Use a 10-digit Indian mobile number."),
        ("full_name", " ", "Enter your name."),
        ("city", "x" * 61, "Use 60 characters or fewer."),
        ("city", "Ben\x00galuru", "Remove any special control characters."),
    ],
)
async def test_explains_bad_values_and_saves_nothing(
    client: AsyncClient, sign_in_as: SignInAs, field: str, value: str, message: str
) -> None:
    await sign_in_as("Ananya Iyer")
    response = await client.patch(URL, json={"household_type": "family", field: value})
    assert response.status_code == 422
    assert response.json()["error"]["field_errors"] == {field: message}
    assert (await client.get(URL)).json()["household_type"] is None


@pytest.mark.parametrize(
    "body",
    [
        {"full_name": None},
        {"household_type": "pirate"},
        # Not ours to set: these must never be saved, or silently ignored.
        {"user_id": "00000000-0000-0000-0000-000000000000"},
        {"photo_key": "someone-elses-photo"},
        {"timezone": "Asia/Tokyo"},
    ],
)
async def test_refuses_fields_that_cannot_be_set(
    client: AsyncClient, sign_in_as: SignInAs, body: dict[str, object]
) -> None:
    await sign_in_as("Ananya Iyer")
    assert (await client.patch(URL, json=body)).status_code == 422


async def test_people_see_and_change_only_their_own_profile(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    await client.patch(URL, json={"city": "Bengaluru"})
    await sign_in_as("Ravi Kumar")
    assert (await client.get(URL)).json()["city"] is None
    await client.patch(URL, json={"city": "Pune"})
    await sign_in_as("Ananya Iyer")
    body = (await client.get(URL)).json()
    assert (body["full_name"], body["city"]) == ("Ananya Iyer", "Bengaluru")


async def test_needs_a_session(client: AsyncClient) -> None:
    assert (await client.get(URL)).status_code == 401
    assert (await client.patch(URL, json={"city": "Pune"})).status_code == 401


async def test_logs_which_fields_changed_but_not_their_values(
    client: AsyncClient, sign_in_as: SignInAs, log_lines: ReadLogs
) -> None:
    await sign_in_as("Ananya Iyer")
    log_lines()
    await client.patch(URL, json={"phone": "9876543210", "city": "Bengaluru"})
    lines = log_lines()
    (event,) = [line for line in lines if line["event"] == "profile.updated"]
    assert event["fields"] == ["city", "phone"]
    assert "9876543210" not in str(lines)
    assert "Bengaluru" not in str(lines)
