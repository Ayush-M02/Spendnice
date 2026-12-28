"""Adding, downloading, replacing and removing a transaction's receipt, through the API."""

import datetime as dt
import hashlib
import io
import json
import zipfile
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from httpx import AsyncClient, Response
from sqlalchemy import select, update
from tests.images import image_bytes
from tests.support import ReadLogs, SignInAs

from spendnice.core.dates import utc_now
from spendnice.core.db import SessionFactory
from spendnice.core.errors import ExternalServiceError
from spendnice.core.limits import MAX_ATTACHMENT_BYTES
from spendnice.core.storage import Storage
from spendnice.modules.transactions import purge_deleted_transactions
from spendnice.modules.transactions.models import Attachment, Transaction
from spendnice.modules.transactions.router import RECEIPTS_PER_USER

URL = "/api/v1/transactions"
LUNCH = {"amount": "450", "category_id": "food", "date": "2026-12-11"}
PDF = b"%PDF-1.7\n1 0 obj << >> endobj\ntrailer << >>\n%%EOF\n"


async def add(client: AsyncClient) -> dict[str, Any]:
    response = await client.post(URL, json=LUNCH)
    assert response.status_code == 201
    body: dict[str, Any] = response.json()
    return body


async def attach(
    client: AsyncClient, transaction_id: str, data: bytes, content_type: str = "image/jpeg"
) -> Response:
    return await client.post(
        f"{URL}/{transaction_id}/attachment", content=data, headers={"Content-Type": content_type}
    )


def storage_of(client: AsyncClient) -> Storage:
    storage: Storage = client._transport.app.state.storage  # type: ignore[attr-defined]
    return storage


async def stored(storage: Storage, key: str) -> bytes | None:
    try:
        return b"".join([chunk async for chunk in storage.open_stream(key)])
    except ExternalServiceError:
        return None


async def keys(session_factory: SessionFactory) -> list[str]:
    async with session_factory() as session:
        return list((await session.scalars(select(Attachment.storage_key))).all())


async def download(client: AsyncClient, url: str) -> httpx.Response:
    redirect = await client.get(url)
    assert redirect.status_code == 302, redirect.text
    async with httpx.AsyncClient() as outside:
        return await outside.get(redirect.headers["location"])


async def test_a_receipt_is_stored_and_downloads_as_sent(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    transaction = await add(client)
    data = image_bytes()
    response = await attach(client, transaction["id"], data)
    assert response.status_code == 200
    attachment = response.json()["attachment"]
    assert attachment == {
        "id": attachment["id"],
        "mime_type": "image/jpeg",
        "size_bytes": len(data),
        "url": f"/api/v1/attachments/{attachment['id']}",
    }
    listed = (await client.get(URL)).json()["items"][0]
    assert listed["attachment"] == attachment
    file = await download(client, attachment["url"])
    assert file.content == data
    assert file.headers["content-type"] == "image/jpeg"
    assert file.headers["content-disposition"] == (
        "attachment; filename*=UTF-8''receipt%2011%20Dec%202026.jpg"
    )
    [key] = await keys(session_factory)
    assert key.startswith("attachments/")
    async with session_factory() as session:
        row = await session.scalar(select(Attachment))
        assert row is not None
        assert row.sha256 == hashlib.sha256(data).hexdigest()


async def test_editing_keeps_the_receipt(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    created = await add(client)
    receipt = (await attach(client, created["id"], PDF, "application/pdf")).json()["attachment"]
    edited = await client.patch(f"{URL}/{created['id']}", json={"amount": "500"})
    assert edited.status_code == 200, edited.text
    assert edited.json()["attachment"] == receipt


@pytest.mark.parametrize(
    ("data", "mime"),
    [
        (PDF, "application/pdf"),
        (image_bytes(kind="PNG"), "image/png"),
        (image_bytes(kind="WEBP"), "image/webp"),
        # An iPhone photo: an ISO-BMFF box whose brand is heic.
        (b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic" + b"\x00" * 64, "image/heic"),
    ],
)
async def test_takes_pdfs_and_other_images(
    client: AsyncClient, sign_in_as: SignInAs, data: bytes, mime: str
) -> None:
    await sign_in_as("Ananya Iyer")
    transaction = await add(client)
    response = await attach(client, transaction["id"], data, "application/octet-stream")
    assert response.json()["attachment"]["mime_type"] == mime


async def test_judges_the_file_by_its_bytes_not_its_label(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    transaction = await add(client)
    for data in (b"MZ\x90\x00 an exe called receipt.jpg", b"date,amount\n2026-12-01,450\n"):
        response = await attach(client, transaction["id"], data, "image/jpeg")
        assert (response.status_code, response.json()["error"]["code"]) == (
            422,
            "UNSUPPORTED_FILE",
        )
    assert await keys(session_factory) == []


@pytest.mark.parametrize("size", [0, MAX_ATTACHMENT_BYTES + 1])
async def test_refuses_empty_and_oversized_files(
    client: AsyncClient, sign_in_as: SignInAs, size: int
) -> None:
    await sign_in_as("Ananya Iyer")
    transaction = await add(client)
    data = image_bytes()
    response = await attach(
        client, transaction["id"], data + b"\0" * (size - len(data)) if size else b""
    )
    assert response.status_code == (413 if size else 422)
    assert (await client.get(URL)).json()["items"][0]["attachment"] is None


async def test_a_new_receipt_replaces_and_deletes_the_old_one(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    transaction = await add(client)
    await attach(client, transaction["id"], image_bytes())
    [first] = await keys(session_factory)
    response = await attach(client, transaction["id"], PDF, "application/pdf")
    assert response.json()["attachment"]["mime_type"] == "application/pdf"
    [second] = await keys(session_factory)
    storage = storage_of(client)
    assert await stored(storage, first) is None
    assert await stored(storage, second) == PDF


async def test_removing_deletes_the_file_and_can_be_repeated(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    transaction = await add(client)
    attachment = (await attach(client, transaction["id"], image_bytes())).json()["attachment"]
    [key] = await keys(session_factory)
    path = f"{URL}/{transaction['id']}/attachment"
    assert (await client.delete(path)).status_code == 204
    assert (await client.delete(path)).status_code == 204
    assert await keys(session_factory) == []
    assert await stored(storage_of(client), key) is None
    assert (await client.get(attachment["url"])).status_code == 404


async def test_a_deleted_transaction_hides_its_receipt_until_undo(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    transaction = await add(client)
    attachment = (await attach(client, transaction["id"], image_bytes())).json()["attachment"]
    await client.delete(f"{URL}/{transaction['id']}")
    assert (await client.get(attachment["url"])).status_code == 404
    assert (await attach(client, transaction["id"], image_bytes())).status_code == 404
    restored = (await client.post(f"{URL}/{transaction['id']}/restore")).json()
    assert restored["attachment"] == attachment
    assert (await client.get(attachment["url"])).status_code == 302


async def test_the_purge_deletes_receipt_files(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    transaction = await add(client)
    await attach(client, transaction["id"], image_bytes())
    [key] = await keys(session_factory)
    now = utc_now()
    async with session_factory() as session, session.begin():
        await session.execute(
            update(Transaction)
            .where(Transaction.id == transaction["id"])
            .values(deleted_at=now - dt.timedelta(days=31))
        )
    storage = storage_of(client)
    assert await purge_deleted_transactions(session_factory, storage, now=now) == 1
    assert await keys(session_factory) == []
    assert await stored(storage, key) is None


async def test_another_person_cannot_add_see_or_remove_one(
    client: AsyncClient, sign_in_as: SignInAs, session_factory: SessionFactory
) -> None:
    await sign_in_as("Ananya Iyer")
    transaction = await add(client)
    attachment = (await attach(client, transaction["id"], image_bytes())).json()["attachment"]
    await sign_in_as("Rohan Mehta")
    assert (await attach(client, transaction["id"], PDF)).status_code == 404
    assert (await client.delete(f"{URL}/{transaction['id']}/attachment")).status_code == 404
    assert (await client.get(attachment["url"])).status_code == 404
    assert len(await keys(session_factory)) == 1


async def test_needs_a_session(client: AsyncClient) -> None:
    path = f"{URL}/7d0b2f3e-8c1a-4e57-9b8e-1f2a3b4c5d6e/attachment"
    assert (await client.post(path, content=PDF)).status_code == 401
    assert (
        await client.get("/api/v1/attachments/7d0b2f3e-8c1a-4e57-9b8e-1f2a3b4c5d6e")
    ).status_code == 401


async def test_logs_nothing_about_the_file(
    client: AsyncClient, sign_in_as: SignInAs, log_lines: ReadLogs
) -> None:
    await sign_in_as("Ananya Iyer")
    transaction = await add(client)
    log_lines()
    attachment = (await attach(client, transaction["id"], PDF, "application/pdf")).json()
    await client.get(attachment["attachment"]["url"])
    text = json.dumps(log_lines())
    # Storage keys start "attachments/"; the route's own path is fine.
    assert "attachments/" not in text.replace("/api/v1/attachments/", "")
    assert "X-Amz-Signature" not in text


async def test_limits_uploads(client: AsyncClient, sign_in_as: SignInAs) -> None:
    await sign_in_as("Ananya Iyer")
    path = f"{URL}/7d0b2f3e-8c1a-4e57-9b8e-1f2a3b4c5d6e/attachment"
    # Each try counts before the transaction is looked up, so these 404s use up the limit.
    for _ in range(RECEIPTS_PER_USER.max_hits):
        assert (await client.post(path, content=PDF)).status_code == 404
    assert (await client.post(path, content=PDF)).status_code == 429


SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
HTML = b"<!doctype html><script>fetch('/api/v1/auth/me')</script>"


def zip_of_unknown_version() -> bytes:
    """An archive Python's zipfile raises NotImplementedError for, not BadZipFile."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "x")
    data = bytearray(buffer.getvalue())
    at = data.find(b"PK\x01\x02") + 6
    data[at : at + 2] = b"\xff\x00"
    return bytes(data)


@pytest.mark.parametrize(
    "data",
    [SVG, HTML, zip_of_unknown_version(), image_bytes(kind="GIF")],
    ids=["svg with script", "html", "crafted zip", "gif"],
)
async def test_refuses_files_a_browser_could_run_or_that_are_not_receipts(
    client: AsyncClient, sign_in_as: SignInAs, data: bytes
) -> None:
    await sign_in_as("Ananya Iyer")
    transaction = await add(client)
    response = await attach(client, transaction["id"], data, "image/png")
    assert (response.status_code, response.json()["error"]["code"]) == (422, "UNSUPPORTED_FILE")


@pytest.mark.parametrize(
    ("data", "mime"),
    [
        (image_bytes() + HTML, "image/jpeg"),
        (
            PDF.replace(b"<< >>", b"<< /OpenAction << /S /JavaScript /JS (app.alert(1)) >> >>"),
            "application/pdf",
        ),
    ],
    ids=["jpeg with html behind it", "pdf with javascript"],
)
async def test_a_receipt_with_a_payload_inside_only_ever_downloads(
    client: AsyncClient, sign_in_as: SignInAs, data: bytes, mime: str
) -> None:
    # Kept as uploaded, as SECURITY.md §5 says. The browser saves it, never shows it inline,
    # and as its real type, so the HTML is never read as a page.
    await sign_in_as("Ananya Iyer")
    transaction = await add(client)
    attachment = (await attach(client, transaction["id"], data, "text/html")).json()["attachment"]
    file = await download(client, attachment["url"])
    assert file.headers["content-type"] == mime
    assert file.headers["content-disposition"].startswith("attachment;")


async def test_a_body_without_a_length_is_still_cut_off_at_the_limit(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    transaction = await add(client)
    sent = 0

    async def endless() -> AsyncIterator[bytes]:
        nonlocal sent
        yield image_bytes()
        while sent < 4 * MAX_ATTACHMENT_BYTES:
            sent += 64 * 1024
            yield b"\0" * 64 * 1024

    response = await client.post(
        f"{URL}/{transaction['id']}/attachment",
        content=endless(),
        headers={"Content-Type": "image/jpeg"},
    )
    assert response.status_code == 413
