"""Receipts and bills attached to transactions (SECURITY.md §5)."""

import hashlib
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import IO

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.dates import format_date
from spendnice.core.errors import ConflictError, ErrorCode, NotFoundError
from spendnice.core.file_types import ATTACHMENT_TYPES, EXTENSIONS, MIME_TYPES, require_file_type
from spendnice.core.limits import MAX_ATTACHMENT_BYTES, MAX_RECEIPT_STORAGE_BYTES
from spendnice.core.live_sync import notify_user_changed
from spendnice.core.logging import get_logger
from spendnice.core.storage import Storage, delete_unused
from spendnice.core.uploads import received_file
from spendnice.modules.transactions import repository
from spendnice.modules.transactions.models import Attachment
from spendnice.modules.transactions.schemas import TransactionDetails
from spendnice.modules.transactions.service import find_live

log = get_logger(__name__)

_NOT_DELETED = "transactions.old_receipt_not_deleted"


async def attach_receipt(
    session: AsyncSession,
    storage: Storage,
    user_id: uuid.UUID,
    transaction_id: uuid.UUID,
    body: AsyncIterator[bytes],
    *,
    recheck: Callable[[], Awaitable[object]],
) -> TransactionDetails:
    """Store an uploaded receipt on the transaction, replacing any it had."""
    # Before reading the body, so nobody uploads 5 MB only to hear the row is not theirs.
    async with session.begin():
        await find_live(session, user_id, transaction_id)
    async with received_file(body, max_bytes=MAX_ATTACHMENT_BYTES) as file:
        kind = require_file_type(file, ATTACHMENT_TYPES)
        size, digest = _measure(file)
        async with session.begin():
            await _require_room(session, user_id, transaction_id, size)
        key = f"{receipts_prefix(user_id)}{uuid.uuid4()}"
        await storage.put_private(key, file, content_type=MIME_TYPES[kind])
    new = Attachment(storage_key=key, mime_type=MIME_TYPES[kind], size_bytes=size, sha256=digest)
    try:
        # The upload may have outlasted the session, such as through a password reset.
        await recheck()
        async with session.begin():
            # Again, in case it was deleted while the file was uploading.
            transaction = await find_live(session, user_id, transaction_id)
            # Locked, or two uploads could each see room for itself.
            await repository.lock_receipts(session, user_id)
            await _require_room(session, user_id, transaction_id, size)
            old_key = await repository.swap_attachment(session, user_id, transaction, new)
            await session.flush()
            details = TransactionDetails.model_validate(transaction)
            await notify_user_changed(session, user_id)
    except BaseException:
        await delete_unused(storage, key, event=_NOT_DELETED)
        raise
    log.info("transactions.receipt_attached", transaction_id=str(transaction_id), kind=kind)
    await delete_unused(storage, old_key, event=_NOT_DELETED)
    return details


async def _require_room(
    session: AsyncSession, user_id: uuid.UUID, transaction_id: uuid.UUID, size: int
) -> None:
    used = await repository.receipt_bytes(session, user_id, excluding_transaction=transaction_id)
    if used + size > MAX_RECEIPT_STORAGE_BYTES:
        raise ConflictError("receipt storage full", code=ErrorCode.RECEIPT_STORAGE_FULL)


def receipts_prefix(user_id: uuid.UUID) -> str:
    """Where the user's receipts are stored: every key starts with this."""
    return f"attachments/{user_id}/"


async def delete_all_receipts(storage: Storage, user_id: uuid.UUID) -> int:
    """Delete every receipt file of a deleted account, live, deleted or half-uploaded."""
    return await storage.delete_prefix(receipts_prefix(user_id))


async def remove_receipt(
    session: AsyncSession, storage: Storage, user_id: uuid.UUID, transaction_id: uuid.UUID
) -> None:
    """Delete the transaction's receipt, if it has one. Safe to repeat."""
    async with session.begin():
        transaction = await find_live(session, user_id, transaction_id)
        old_key = await repository.swap_attachment(session, user_id, transaction, None)
        if old_key is not None:
            await notify_user_changed(session, user_id)
    if old_key is not None:
        log.info("transactions.receipt_removed", transaction_id=str(transaction_id))
    await delete_unused(storage, old_key, event=_NOT_DELETED)


async def receipt_download_url(
    session: AsyncSession, storage: Storage, user_id: uuid.UUID, attachment_id: uuid.UUID
) -> str:
    """Return a link to download the user's receipt that works for 60 seconds."""
    async with session.begin():
        found = await repository.find_attachment(session, user_id, attachment_id)
    if found is None:
        raise NotFoundError("no such receipt")
    attachment, day = found
    extension = next(
        EXTENSIONS[kind] for kind, mime in MIME_TYPES.items() if mime == attachment.mime_type
    )
    # Our own name, never the uploaded one: "receipt 11 Dec 2026.jpg".
    return await storage.signed_get_url(
        attachment.storage_key,
        file_name=f"receipt {format_date(day)}.{extension}",
        content_type=attachment.mime_type,
    )


def _measure(file: IO[bytes]) -> tuple[int, str]:
    digest, size = hashlib.sha256(), 0
    while chunk := file.read(64 * 1024):
        digest.update(chunk)
        size += len(chunk)
    file.seek(0)
    return size, digest.hexdigest()
