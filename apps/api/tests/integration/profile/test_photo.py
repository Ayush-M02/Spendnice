"""Uploading, showing and removing the profile photo, through the API."""

from collections.abc import AsyncIterator

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import delete, select
from tests.images import image_bytes, open_image
from tests.support import ReadLogs, SignInAs

from spendnice.core.db import SessionFactory
from spendnice.core.errors import ExternalServiceError
from spendnice.core.limits import MAX_PROFILE_PHOTO_BYTES
from spendnice.core.storage import Storage
from spendnice.modules.auth.models import UserSession
from spendnice.modules.profile.models import Profile

URL = "/api/v1/profile/photo"


async def upload(client: AsyncClient, data: bytes, content_type: str = "image/jpeg") -> Response:
    return await client.put(URL, content=data, headers={"Content-Type": content_type})


def storage_of(client: AsyncClient) -> Storage:
    storage: Storage = client._transport.app.state.storage  # type: ignore[attr-defined]
    return storage


async def exists(storage: Storage, key: str) -> bool:
    try:
        async for _ in storage.open_stream(key):
            return True
    except ExternalServiceError:
        return False
    return True


def key_of(photo_url: str) -> str:
    return photo_url.rpartition("?v=")[2]


async def test_an_uploaded_photo_shows_everywhere(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    assert (await client.get("/api/v1/profile")).json()["photo_url"] is None

    response = await upload(client, image_bytes())
    assert response.status_code == 200
    photo_url = response.json()["photo_url"]
    assert photo_url.startswith(f"{URL}?v=")
    assert (await client.get("/api/v1/auth/me")).json()["photo_url"] == photo_url

    shown = await client.get(photo_url)
    assert shown.status_code == 200
    assert shown.headers["content-type"] == "image/webp"
    assert shown.headers["cache-control"] == "private, no-store"
    assert open_image(shown.content).size == (512, 512)


async def test_a_new_photo_replaces_and_deletes_the_old_one(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    first = (await upload(client, image_bytes())).json()["photo_url"]
    second = (await upload(client, image_bytes(kind="PNG"), "image/png")).json()["photo_url"]
    assert first != second
    storage = storage_of(client)
    user_folder = await _folder(client)
    assert not await exists(storage, f"{user_folder}/{key_of(first)}")
    assert await exists(storage, f"{user_folder}/{key_of(second)}")


async def test_removing_deletes_the_file_and_can_be_repeated(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    photo_url = (await upload(client, image_bytes())).json()["photo_url"]
    folder = await _folder(client)
    assert (await client.delete(URL)).status_code == 204
    assert (await client.delete(URL)).status_code == 204
    assert (await client.get("/api/v1/profile")).json()["photo_url"] is None
    assert (await client.get(URL)).status_code == 404
    assert not await exists(storage_of(client), f"{folder}/{key_of(photo_url)}")


async def test_judges_the_file_by_its_bytes_not_its_label(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    response = await upload(client, b"%PDF-1.7 pretending", "image/png")
    assert (response.status_code, response.json()["error"]["code"]) == (422, "UNSUPPORTED_FILE")
    assert (await upload(client, image_bytes(), "text/plain")).status_code == 200


@pytest.mark.parametrize("size", [0, MAX_PROFILE_PHOTO_BYTES + 1])
async def test_refuses_empty_and_oversized_files(
    client: AsyncClient, sign_in_as: SignInAs, size: int
) -> None:
    await sign_in_as("Ananya Iyer")
    data = image_bytes()
    response = await upload(client, data + b"\0" * (size - len(data)) if size else b"")
    assert response.status_code == (413 if size else 422)
    assert (await client.get("/api/v1/profile")).json()["photo_url"] is None


async def test_people_see_and_change_only_their_own_photo(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    ananyas = (await upload(client, image_bytes())).json()["photo_url"]
    await sign_in_as("Ravi Kumar")
    assert (await client.get(ananyas)).status_code == 404
    assert (await client.delete(URL)).status_code == 204
    await sign_in_as("Ananya Iyer")
    assert (await client.get(ananyas)).status_code == 200


async def test_needs_a_session(client: AsyncClient) -> None:
    assert (await upload(client, image_bytes())).status_code == 401
    assert (await client.get(URL)).status_code == 401
    assert (await client.delete(URL)).status_code == 401


async def test_limits_uploads(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    data = image_bytes((64, 64))
    statuses = [(await upload(client, data)).status_code for _ in range(11)]
    assert statuses == [200] * 10 + [429]


async def test_logs_nothing_about_the_file(
    client: AsyncClient, sign_in_as: SignInAs, log_lines: ReadLogs
) -> None:
    await sign_in_as("Ananya Iyer")
    log_lines()
    photo_url = (await upload(client, image_bytes())).json()["photo_url"]
    events = [line["event"] for line in log_lines()]
    assert "profile.photo_changed" in events
    assert key_of(photo_url) not in str(events)


async def _folder(client: AsyncClient) -> str:
    user_id = (await client.get("/api/v1/auth/me")).json()["id"]
    return f"profile-photos/{user_id}"


async def test_an_upload_that_outlasts_its_session_changes_nothing(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")

    async def signed_out_midway() -> AsyncIterator[bytes]:
        async with session_factory() as session, session.begin():
            await session.execute(delete(UserSession))
        yield image_bytes()

    response = await client.put(
        "/api/v1/profile/photo",
        content=signed_out_midway(),
        headers={"Content-Type": "image/jpeg"},
    )
    assert response.status_code == 401
    async with session_factory() as session:
        assert (await session.scalars(select(Profile.photo_key))).one() is None
