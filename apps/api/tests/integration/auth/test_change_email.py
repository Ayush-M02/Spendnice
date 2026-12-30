"""Moving an account to a new email address, through the API."""

from datetime import UTC, datetime, timedelta

import pytest
import time_machine
from httpx import AsyncClient, Response
from sqlalchemy import select
from tests.support import APP_ORIGIN, Outbox, ReadLogs, SignInAs, token_in

from spendnice.core.audit import AuditEvent
from spendnice.core.db import SessionFactory
from spendnice.modules.auth.cookie import SESSION_COOKIE
from spendnice.modules.auth.models import User

EMAIL = "ananya@example.com"
NEW = "ananya.iyer@example.net"
OTHER = "ravi@example.com"
PASSWORD = "a short sentence"


async def post(client: AsyncClient, path: str, **body: object) -> Response:
    return await client.post(f"/api/v1/auth/{path}", json=body)


async def me(client: AsyncClient) -> dict[str, object]:
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 200
    body: dict[str, object] = response.json()
    return body


async def make_account(client: AsyncClient, outbox: Outbox, email: str, name: str) -> None:
    """An account, signed in on `client` with a session of its own."""
    await post(client, "sign-up", full_name=name, email=email, password=PASSWORD)
    client.cookies.clear()
    assert (await post(client, "sign-in", email=email, password=PASSWORD)).status_code == 204


@pytest.fixture
async def ananya(client: AsyncClient, outbox: Outbox) -> None:
    await make_account(client, outbox, EMAIL, "Ananya Iyer")


async def ask(client: AsyncClient, new_email: str = NEW, password: str = PASSWORD) -> Response:
    return await post(client, "change-email", new_email=new_email, current_password=password)


async def ask_and_get_link(client: AsyncClient, outbox: Outbox, new_email: str = NEW) -> str:
    assert (await ask(client, new_email)).status_code == 202
    (to_old, notice), (to_new, link) = await outbox.deliver()
    assert (to_new, to_old) == (new_email.lower(), EMAIL)
    assert link.button_url.startswith(f"{APP_ORIGIN}/confirm-email#token=")
    assert notice.subject == "Your Spendnice email is about to change"
    assert "#token=" not in notice.button_url
    return token_in(link)


@pytest.mark.usefixtures("ananya")
async def test_the_link_moves_the_account_and_keeps_it_signed_in(
    client: AsyncClient, outbox: Outbox, session_factory: SessionFactory
) -> None:
    token = await ask_and_get_link(client, outbox, "Ananya.Iyer@Example.NET")
    assert (await me(client))["pending_email"] == NEW
    assert (await me(client))["email"] == EMAIL

    session = client.cookies[SESSION_COOKIE]
    assert (await post(client, "confirm-email", token=token)).status_code == 204
    assert (await post(client, "confirm-email", token=token)).status_code == 410
    assert client.cookies[SESSION_COOKIE] == session
    body = await me(client)
    assert (body["email"], body["pending_email"]) == (NEW, None)

    client.cookies.clear()
    assert (await post(client, "sign-in", email=EMAIL, password=PASSWORD)).status_code == 401
    assert (await post(client, "sign-in", email=NEW, password=PASSWORD)).status_code == 204
    async with session_factory() as db:
        events = set((await db.scalars(select(AuditEvent.event))).all())
    assert {"auth.email_change_requested", "auth.email_changed"} <= events


@pytest.mark.usefixtures("ananya")
async def test_only_the_newest_link_works(client: AsyncClient, outbox: Outbox) -> None:
    first = await ask_and_get_link(client, outbox)
    second = await ask_and_get_link(client, outbox, "ananya@example.org")
    assert (await post(client, "confirm-email", token=first)).status_code == 410
    assert (await post(client, "confirm-email", token=second)).status_code == 204
    assert (await me(client))["email"] == "ananya@example.org"


@pytest.mark.usefixtures("ananya")
async def test_older_links_stop_working_once_the_email_changes(
    client: AsyncClient, outbox: Outbox
) -> None:
    await post(client, "forgot-password", email=EMAIL)
    ((_, reset),) = await outbox.deliver()
    token = await ask_and_get_link(client, outbox)
    assert (await post(client, "confirm-email", token=token)).status_code == 204
    response = await post(client, "reset-password", token=token_in(reset), password="x" * 12)
    assert response.status_code == 410


@pytest.mark.usefixtures("ananya")
async def test_resetting_the_password_cancels_the_change(
    client: AsyncClient, outbox: Outbox
) -> None:
    token = await ask_and_get_link(client, outbox)
    await post(client, "forgot-password", email=EMAIL)
    ((_, reset),) = await outbox.deliver()
    new_password = "quite another sentence"
    response = await post(client, "reset-password", token=token_in(reset), password=new_password)
    assert response.status_code == 204
    assert (await post(client, "confirm-email", token=token)).status_code == 410
    await post(client, "sign-in", email=EMAIL, password=new_password)
    body = await me(client)
    assert (body["email"], body["pending_email"]) == (EMAIL, None)


@pytest.mark.usefixtures("ananya")
async def test_changing_the_password_cancels_the_change(
    client: AsyncClient, outbox: Outbox
) -> None:
    token = await ask_and_get_link(client, outbox)
    response = await post(
        client, "change-password", current_password=PASSWORD, new_password="quite another one"
    )
    assert response.status_code == 204
    assert (await me(client))["pending_email"] is None
    assert (await post(client, "confirm-email", token=token)).status_code == 410


@pytest.mark.usefixtures("ananya")
async def test_links_expire_after_a_day(client: AsyncClient, outbox: Outbox) -> None:
    with time_machine.travel(datetime.now(UTC), tick=False) as clock:
        token = await ask_and_get_link(client, outbox)
        clock.shift(timedelta(hours=24, seconds=1))
        assert (await post(client, "confirm-email", token=token)).status_code == 410
    assert (await me(client))["email"] == EMAIL


async def test_a_taken_address_gets_the_same_answer_and_no_link(
    client: AsyncClient, outbox: Outbox
) -> None:
    await make_account(client, outbox, OTHER, "Ravi Kumar")
    client.cookies.clear()
    await make_account(client, outbox, EMAIL, "Ananya Iyer")
    response = await ask(client, "Ravi@example.com")
    assert (response.status_code, response.json()) == (202, {"next_step": "check_email"})
    (to_old, _), (to_taken, content) = await outbox.deliver()
    assert (to_taken, to_old) == (OTHER, EMAIL)
    assert content.subject == "This email already has a Spendnice account"
    assert "#token=" not in content.button_url


@pytest.mark.usefixtures("ananya")
async def test_an_address_taken_before_the_link_is_used_is_refused(
    client: AsyncClient, outbox: Outbox
) -> None:
    token = await ask_and_get_link(client, outbox)
    other = AsyncClient(transport=client._transport, base_url=client.base_url)
    other.headers.update(client.headers)
    await make_account(other, outbox, NEW, "Someone Else")
    response = await post(client, "confirm-email", token=token)
    assert (response.status_code, response.json()["error"]["code"]) == (409, "EMAIL_TAKEN")
    assert (await me(client))["email"] == EMAIL


@pytest.mark.usefixtures("ananya")
async def test_needs_the_password_and_a_different_address(
    client: AsyncClient, outbox: Outbox
) -> None:
    response = await ask(client, password="not the password")
    assert response.status_code == 422
    assert response.json()["error"]["field_errors"] == {
        "current_password": "That isn't your current password."
    }
    response = await ask(client, "ANANYA@example.com")
    assert response.json()["error"]["field_errors"] == {"new_email": "That's already your email."}
    response = await ask(client, "not an email")
    assert response.json()["error"]["field_errors"].keys() == {"new_email"}
    assert outbox.jobs == []
    assert (await me(client))["pending_email"] is None


async def test_needs_a_session(client: AsyncClient) -> None:
    assert (await ask(client)).status_code == 401


@pytest.mark.usefixtures("ananya")
async def test_limits_requests(client: AsyncClient) -> None:
    statuses = [(await ask(client, f"a{n}@example.net")).status_code for n in range(6)]
    assert statuses == [202] * 5 + [429]


@pytest.mark.usefixtures("ananya")
async def test_logs_no_addresses_or_tokens(
    client: AsyncClient, outbox: Outbox, log_lines: ReadLogs
) -> None:
    log_lines()
    token = await ask_and_get_link(client, outbox)
    await post(client, "confirm-email", token=token)
    lines = str(log_lines())
    for secret in (EMAIL, NEW, token, PASSWORD):
        assert secret not in lines
    assert NEW not in str(outbox.jobs)


@pytest.mark.usefixtures("ananya")
async def test_the_notice_reaches_the_old_address_even_after_the_link_is_used(
    client: AsyncClient, outbox: Outbox
) -> None:
    assert (await ask(client)).status_code == 202
    assert EMAIL not in str(outbox.jobs)
    notice = outbox.jobs.pop(0)
    ((_, link),) = await outbox.deliver()
    assert (await post(client, "confirm-email", token=token_in(link))).status_code == 204
    outbox.jobs = [notice]
    ((to, content),) = await outbox.deliver()
    assert (to, content.subject) == (EMAIL, "Your Spendnice email is about to change")


@pytest.mark.usefixtures("ananya")
async def test_moving_the_account_unlinks_google(
    client: AsyncClient, outbox: Outbox, session_factory: SessionFactory
) -> None:
    async with session_factory() as session, session.begin():
        (await session.scalars(select(User))).one().google_sub = "google-1"
    token = await ask_and_get_link(client, outbox)
    assert (await post(client, "confirm-email", token=token)).status_code == 204
    async with session_factory() as session:
        assert (await session.scalars(select(User.google_sub))).one() is None


@pytest.mark.usefixtures("ananya")
async def test_only_the_account_that_asked_can_confirm(
    client: AsyncClient, outbox: Outbox, sign_in_as: SignInAs
) -> None:
    token = await ask_and_get_link(client, outbox)
    client.cookies.clear()
    signed_out = await post(client, "confirm-email", token=token)
    assert signed_out.status_code == 403
    assert signed_out.json()["error"]["code"] == "SIGN_IN_TO_CONFIRM"
    await sign_in_as("Rohan Mehta")
    assert (await post(client, "confirm-email", token=token)).status_code == 403
    client.cookies.clear()
    # Neither refusal used the link up.
    await post(client, "sign-in", email=EMAIL, password=PASSWORD)
    assert (await post(client, "confirm-email", token=token)).status_code == 204
