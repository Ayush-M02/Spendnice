import pytest
from httpx import AsyncClient
from tests.support import PRODUCTION_MAIL, make_settings

from spendnice.core.db import SessionFactory
from spendnice.scripts.seed_demo import EMAIL, PASSWORD, refuse_unless_local, seed


async def test_the_demo_user_can_sign_in_and_is_made_once(
    client: AsyncClient, session_factory: SessionFactory
) -> None:
    assert await seed(session_factory)
    assert not await seed(session_factory)

    response = await client.post(
        "/api/v1/auth/sign-in", json={"email": EMAIL, "password": PASSWORD}
    )
    assert response.status_code == 204
    assert (await client.get("/api/v1/auth/me")).json()["is_email_verified"]
    profile = (await client.get("/api/v1/profile")).json()
    assert (profile["full_name"], profile["city"]) == ("Ananya Iyer", "Bengaluru")


async def test_seeding_again_keeps_edits(
    client: AsyncClient, session_factory: SessionFactory
) -> None:
    await seed(session_factory)
    await client.post("/api/v1/auth/sign-in", json={"email": EMAIL, "password": PASSWORD})
    await client.patch("/api/v1/profile", json={"city": "Pune"})
    await seed(session_factory)
    assert (await client.get("/api/v1/profile")).json()["city"] == "Pune"


@pytest.mark.parametrize("env", ["test", "staging", "production"])
def test_refuses_to_run_anywhere_but_locally(env: str) -> None:
    with pytest.raises(SystemExit):
        refuse_unless_local(make_settings(env=env, **PRODUCTION_MAIL))


def test_runs_locally() -> None:
    refuse_unless_local(make_settings(env="local"))
