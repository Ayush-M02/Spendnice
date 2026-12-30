"""Signing in with Google, through the API, against a fake Google."""

import time
from collections.abc import Iterator
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from sqlalchemy import select
from tests.google import CLIENT_ID, FakeGoogle, new_key
from tests.support import APP_ORIGIN, Outbox, ReadLogs, SignInAs, swapped_state, token_in

from spendnice.core.audit import AuditEvent
from spendnice.core.db import SessionFactory
from spendnice.modules.auth.cookie import GOOGLE_FLOW_COOKIE, SESSION_COOKIE
from spendnice.modules.auth.models import User
from spendnice.modules.profile.models import Profile

START = "/api/v1/auth/google/start"
CALLBACK = "/api/v1/auth/google/callback"
EMAIL = "ananya@example.com"
PASSWORD = "a short sentence"
# `hd`: the address is on a Google Workspace domain, so Google's word about it is current.
PERSON = {"sub": "google-1", "email": EMAIL, "name": "Ananya Iyer", "hd": "example.com"}


@pytest.fixture
def google(running_app: FastAPI) -> Iterator[FakeGoogle]:
    fake = FakeGoogle()
    with swapped_state(running_app, "google", fake.client(APP_ORIGIN)):
        yield fake


def query_of(url: str) -> dict[str, str]:
    return {name: values[0] for name, values in parse_qs(urlsplit(url).query).items()}


async def go_to_google(client: AsyncClient, **params: str) -> str:
    response = await client.get(START, params=params)
    assert response.status_code == 303
    return response.headers["location"]


async def sign_in_with_google(
    client: AsyncClient, google: FakeGoogle, claims: dict[str, Any] = PERSON, **params: str
) -> Response:
    """The whole round trip: our start, Google's sign-in, our callback."""
    at_google = await go_to_google(client, **params)
    code = google.sign_in(at_google, claims)
    return await client.get(CALLBACK, params={"code": code, "state": query_of(at_google)["state"]})


def sent_to(response: Response) -> str:
    assert response.status_code == 303
    return response.headers["location"]


async def users(session_factory: SessionFactory) -> list[User]:
    async with session_factory() as session:
        return list((await session.scalars(select(User))).all())


async def events(session_factory: SessionFactory) -> list[str]:
    async with session_factory() as session:
        return list(
            (await session.scalars(select(AuditEvent.event).order_by(AuditEvent.created_at))).all()
        )


async def test_hidden_and_closed_until_google_is_set_up(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/config")).json()["google_sign_in"] is False
    assert (await client.get(START)).status_code == 404
    assert (await client.get(CALLBACK, params={"code": "c", "state": "s"})).status_code == 404


@pytest.mark.usefixtures("google")
async def test_start_sends_the_browser_to_google_with_pkce(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/config")).json()["google_sign_in"] is True
    response = await client.get(START)
    at_google = sent_to(response)
    assert at_google.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    query = query_of(at_google)
    assert query["redirect_uri"] == f"{APP_ORIGIN}{CALLBACK}"
    assert query["scope"] == "openid email profile"
    assert query["code_challenge_method"] == "S256"
    assert len(query["state"]) >= 40
    assert len(query["nonce"]) >= 40
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{GOOGLE_FLOW_COOKIE}=")
    parts = {part.strip().lower() for part in cookie.split(";")[1:]}
    assert {"httponly", "secure", "samesite=lax", "path=/", "max-age=600"} <= parts
    # The verifier never leaves this server except to Google's token endpoint.
    assert query["state"] not in cookie


async def test_a_new_person_gets_a_verified_account_and_a_session(
    client: AsyncClient, google: FakeGoogle, session_factory: SessionFactory
) -> None:
    response = await sign_in_with_google(client, google)
    assert sent_to(response) == "/wallet"
    session_cookie = next(
        header
        for header in response.headers.get_list("set-cookie")
        if header.startswith(f"{SESSION_COOKIE}=")
    )
    assert "max-age=2592000" in session_cookie.lower()
    assert any(
        header.startswith(f"{GOOGLE_FLOW_COOKIE}=") and "max-age=0" in header.lower()
        for header in response.headers.get_list("set-cookie")
    )

    me = (await client.get("/api/v1/auth/me")).json()
    assert (me["email"], me["full_name"]) == (EMAIL, "Ananya Iyer")
    assert me["password_changed_on"] is None
    (user,) = await users(session_factory)
    assert (user.google_sub, user.password_hash) == ("google-1", None)
    assert user.terms_accepted_at is not None
    assert await events(session_factory) == ["auth.sign_up", "auth.google_sign_in"]


async def test_the_google_account_finds_its_user_even_after_an_email_change(
    client: AsyncClient, google: FakeGoogle, session_factory: SessionFactory
) -> None:
    await sign_in_with_google(client, google)
    client.cookies.clear()
    response = await sign_in_with_google(client, google, PERSON | {"email": "new@example.com"})
    assert sent_to(response) == "/wallet"
    assert len(await users(session_factory)) == 1
    assert (await client.get("/api/v1/auth/me")).json()["email"] == EMAIL


async def test_without_keep_me_signed_in_the_cookie_ends_with_the_browser(
    client: AsyncClient, google: FakeGoogle
) -> None:
    response = await sign_in_with_google(client, google, keep_signed_in="false")
    session_cookie = next(
        header
        for header in response.headers.get_list("set-cookie")
        if header.startswith(f"{SESSION_COOKIE}=")
    )
    assert "max-age" not in session_cookie.lower()


async def test_a_verified_account_with_the_email_is_linked_and_keeps_its_password(
    client: AsyncClient, google: FakeGoogle, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    async with session_factory() as session, session.begin():
        user = (await session.scalars(select(User))).one()
        user.email_verified_at = user.created_at
    client.cookies.clear()
    assert sent_to(await sign_in_with_google(client, google)) == "/wallet"
    (user,) = await users(session_factory)
    assert user.google_sub == "google-1"
    client.cookies.clear()
    body = {"email": EMAIL, "password": PASSWORD}
    assert (await client.post("/api/v1/auth/sign-in", json=body)).status_code == 204
    assert "auth.google_linked" in await events(session_factory)


async def test_an_unverified_account_with_the_email_loses_its_password_and_sessions(
    client: AsyncClient, google: FakeGoogle, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    # Someone signed up with Ananya's address, never verified it, and asked to move it.
    await sign_in_as("Ananya Iyer")
    squatter = client.cookies[SESSION_COOKIE]
    body = {"new_email": "elsewhere@example.com", "current_password": PASSWORD}
    assert (await client.post("/api/v1/auth/change-email", json=body)).status_code == 202
    client.cookies.clear()
    assert sent_to(await sign_in_with_google(client, google)) == "/wallet"
    (user,) = await users(session_factory)
    assert (user.google_sub, user.password_hash) == ("google-1", None)
    assert user.email_verified_at is not None
    me = await client.get("/api/v1/auth/me")
    assert (me.status_code, me.json()["pending_email"]) == (200, None)
    squatters_me = await client.get(
        "/api/v1/auth/me", headers={"Cookie": f"{SESSION_COOKIE}={squatter}"}
    )
    assert squatters_me.status_code == 401
    client.cookies.clear()
    body = {"email": EMAIL, "password": PASSWORD}
    assert (await client.post("/api/v1/auth/sign-in", json=body)).status_code == 401


async def test_an_account_is_not_linked_when_google_does_not_run_the_mailbox(
    client: AsyncClient, google: FakeGoogle, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    client.cookies.clear()
    stale = {name: value for name, value in PERSON.items() if name != "hd"}
    assert sent_to(await sign_in_with_google(client, google, stale)) == (
        "/sign-in?google_error=failed"
    )
    (user,) = await users(session_factory)
    assert user.google_sub is None
    assert user.password_hash is not None


async def test_an_email_linked_to_another_google_account_is_refused(
    client: AsyncClient, google: FakeGoogle, session_factory: SessionFactory
) -> None:
    await sign_in_with_google(client, google)
    client.cookies.clear()
    response = await sign_in_with_google(client, google, PERSON | {"sub": "google-2"})
    assert sent_to(response) == "/sign-in?google_error=failed"
    assert SESSION_COOKIE not in client.cookies
    assert len(await users(session_factory)) == 1


async def test_an_email_google_has_not_verified_is_refused(
    client: AsyncClient, google: FakeGoogle, session_factory: SessionFactory
) -> None:
    response = await sign_in_with_google(client, google, PERSON | {"email_verified": False})
    assert sent_to(response) == "/sign-in?google_error=unverified"
    assert await users(session_factory) == []


async def test_cancelling_at_google_goes_back_to_sign_in(
    client: AsyncClient, google: FakeGoogle
) -> None:
    at_google = await go_to_google(client)
    response = await client.get(
        CALLBACK, params={"error": "access_denied", "state": query_of(at_google)["state"]}
    )
    assert sent_to(response) == "/sign-in?google_error=cancelled"


@pytest.mark.parametrize(
    "claims",
    [
        {"aud": "someone-elses-app"},
        {"iss": "https://evil.example.com"},
        {"exp": int(time.time()) - 3600},
        {"nonce": "not-the-one-we-sent"},
    ],
    ids=["audience", "issuer", "expired", "nonce"],
)
async def test_refuses_id_tokens_that_are_not_for_this_sign_in(
    client: AsyncClient, google: FakeGoogle, session_factory: SessionFactory, claims: dict[str, Any]
) -> None:
    response = await sign_in_with_google(client, google, PERSON | claims)
    assert sent_to(response) == "/sign-in?google_error=failed"
    assert await users(session_factory) == []


async def test_refuses_id_tokens_signed_with_another_key(
    client: AsyncClient, google: FakeGoogle, session_factory: SessionFactory
) -> None:
    at_google = await go_to_google(client)
    code = google.sign_in(at_google, PERSON, key=new_key("k1"))
    response = await client.get(
        CALLBACK, params={"code": code, "state": query_of(at_google)["state"]}
    )
    assert sent_to(response) == "/sign-in?google_error=failed"
    assert await users(session_factory) == []


async def test_fetches_google_keys_again_after_a_rotation(
    client: AsyncClient, google: FakeGoogle
) -> None:
    assert sent_to(await sign_in_with_google(client, google)) == "/wallet"
    google.key = new_key("k2")
    client.cookies.clear()
    assert sent_to(await sign_in_with_google(client, google)) == "/wallet"
    assert google.certs_fetched == 2


async def test_the_callback_belongs_to_the_browser_that_started(
    client: AsyncClient, google: FakeGoogle
) -> None:
    at_google = await go_to_google(client)
    code = google.sign_in(at_google, PERSON)
    state = query_of(at_google)["state"]
    # Another browser, sent the link by an attacker, has no flow cookie.
    flow = client.cookies[GOOGLE_FLOW_COOKIE]
    client.cookies.clear()
    response = await client.get(CALLBACK, params={"code": code, "state": state})
    assert sent_to(response) == "/sign-in?google_error=failed"
    # Nor does a mismatched state pass.
    client.cookies.set(GOOGLE_FLOW_COOKIE, flow)
    response = await client.get(CALLBACK, params={"code": code, "state": "x" + state})
    assert sent_to(response) == "/sign-in?google_error=failed"


async def test_google_being_down_goes_back_to_sign_in(
    client: AsyncClient, google: FakeGoogle
) -> None:
    at_google = await go_to_google(client)
    code = google.sign_in(at_google, PERSON)
    google.is_down = True
    response = await client.get(
        CALLBACK, params={"code": code, "state": query_of(at_google)["state"]}
    )
    assert sent_to(response) == "/sign-in?google_error=failed"


async def test_a_code_works_once(client: AsyncClient, google: FakeGoogle) -> None:
    at_google = await go_to_google(client)
    code = google.sign_in(at_google, PERSON)
    params = {"code": code, "state": query_of(at_google)["state"]}
    flow = client.cookies[GOOGLE_FLOW_COOKIE]
    assert sent_to(await client.get(CALLBACK, params=params)) == "/wallet"
    client.cookies.set(GOOGLE_FLOW_COOKIE, flow)
    assert sent_to(await client.get(CALLBACK, params=params)) == "/sign-in?google_error=failed"


async def test_a_name_google_does_not_have_falls_back_to_the_email(
    client: AsyncClient, google: FakeGoogle, session_factory: SessionFactory
) -> None:
    await sign_in_with_google(client, google, {"sub": "g", "email": "ravi.k@gmail.com"})
    async with session_factory() as session:
        name = await session.scalar(select(Profile.full_name))
    assert name == "ravi.k"


async def test_logs_no_email_or_google_id(
    client: AsyncClient, google: FakeGoogle, log_lines: ReadLogs
) -> None:
    log_lines()
    await sign_in_with_google(client, google)
    lines = str(log_lines())
    assert EMAIL not in lines
    assert "google-1" not in lines
    assert CLIENT_ID not in lines


async def test_people_without_a_password_can_set_one_by_email(
    client: AsyncClient, google: FakeGoogle, outbox: Outbox
) -> None:
    await sign_in_with_google(client, google)
    assert (
        await client.post("/api/v1/auth/forgot-password", json={"email": EMAIL})
    ).status_code == 202
    ((to, content),) = await outbox.deliver()
    assert to == EMAIL
    body = {"token": token_in(content), "password": PASSWORD}
    assert (await client.post("/api/v1/auth/reset-password", json=body)).status_code == 204
    client.cookies.clear()
    body = {"email": EMAIL, "password": PASSWORD}
    assert (await client.post("/api/v1/auth/sign-in", json=body)).status_code == 204


async def test_refuses_an_email_our_own_forms_would_refuse(
    client: AsyncClient, google: FakeGoogle, session_factory: SessionFactory
) -> None:
    claims = PERSON | {"email": "not-an-email"}
    assert (
        sent_to(await sign_in_with_google(client, google, claims)) == "/sign-in?google_error=failed"
    )
    assert await users(session_factory) == []


async def test_no_account_is_made_when_google_does_not_run_the_mailbox(
    client: AsyncClient, google: FakeGoogle, session_factory: SessionFactory
) -> None:
    stale = {name: value for name, value in PERSON.items() if name != "hd"}
    response = await sign_in_with_google(client, google, stale)
    assert sent_to(response) == "/sign-in?google_error=unverified"
    assert await users(session_factory) == []
