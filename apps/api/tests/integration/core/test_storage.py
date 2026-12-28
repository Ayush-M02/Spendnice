import io
from collections.abc import AsyncIterator

import pytest
from httpx import AsyncClient
from tests.support import make_settings

from spendnice.core.config import Settings
from spendnice.core.errors import ExternalServiceError
from spendnice.core.storage import Storage

KEY = "attachments/u1/file"


@pytest.fixture(scope="module")
async def storage(settings: Settings, bucket: str) -> AsyncIterator[Storage]:
    async with Storage.connect(settings) as storage:
        yield storage


async def read(storage: Storage, key: str) -> bytes:
    return b"".join([chunk async for chunk in storage.open_stream(key)])


async def test_stores_streams_and_deletes(storage: Storage) -> None:
    data = bytes(range(256)) * 1000
    await storage.put_private(KEY, io.BytesIO(data), content_type="image/png")
    assert await read(storage, KEY) == data
    await storage.delete(KEY)
    await storage.delete(KEY)
    with pytest.raises(ExternalServiceError):
        await read(storage, KEY)


async def test_deletes_everything_under_a_prefix_and_nothing_beside_it(storage: Storage) -> None:
    keys = [f"attachments/p1/{n}" for n in range(3)]
    neighbour = "attachments/p10/file"
    for key in [*keys, neighbour]:
        await storage.put_private(key, io.BytesIO(b"x"), content_type="image/png")
    assert await storage.delete_prefix("attachments/p1/") == 3
    assert await storage.delete_prefix("attachments/p1/") == 0
    assert await read(storage, neighbour) == b"x"
    # Without the slash, p1 would also take p10's files.
    with pytest.raises(ValueError, match="end with /"):
        await storage.delete_prefix("attachments/p1")
    await storage.delete(neighbour)


async def test_objects_are_private_except_through_a_signed_url(
    storage: Storage, settings: Settings
) -> None:
    await storage.put_private(KEY, io.BytesIO(b"bill"), content_type="image/png")
    url = await storage.signed_get_url(KEY, file_name='बिल "1".png', content_type="image/png")
    async with AsyncClient() as client:
        public = await client.get(f"{settings.s3_endpoint_url}/{settings.s3_bucket}/{KEY}")
        signed = await client.get(url)
    assert public.status_code == 403
    assert signed.content == b"bill"
    assert signed.headers["x-amz-server-side-encryption"] == "AES256"
    assert signed.headers["content-type"] == "image/png"
    assert signed.headers["content-disposition"].startswith("attachment; filename*=UTF-8''%E0")
    assert "X-Amz-Expires=60&" in url


async def test_signs_for_the_host_the_browser_can_reach(settings: Settings) -> None:
    public = settings.model_copy(update={"s3_public_endpoint_url": "https://files.example.in"})
    async with Storage.connect(public) as storage:
        url = await storage.signed_get_url(KEY, file_name="a.png", content_type="image/png")
    assert url.startswith("https://files.example.in/")


async def test_unreachable_storage_is_an_external_error() -> None:
    async with Storage.connect(make_settings()) as storage:
        with pytest.raises(ExternalServiceError):
            await storage.delete(KEY)
