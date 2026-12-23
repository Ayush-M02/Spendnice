"""The signed-in user's transactions."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import RedirectResponse

from spendnice.core.db import DbSession
from spendnice.core.file_types import ATTACHMENT_TYPES, MIME_TYPES
from spendnice.core.rate_limit import Limit, Limiter
from spendnice.core.storage import Store
from spendnice.modules.auth import CurrentUser, SignedIn, WriteLimit
from spendnice.modules.transactions import receipts, service
from spendnice.modules.transactions.schemas import (
    SuggestionDetails,
    SuggestionQuery,
    TransactionCreate,
    TransactionDetails,
    TransactionFilters,
    TransactionPage,
    TransactionSaved,
    TransactionStats,
    TransactionUpdate,
)
from spendnice.modules.transactions.watch import Watch

router = APIRouter(prefix="/transactions", tags=["transactions"], dependencies=[SignedIn])
attachments_router = APIRouter(
    prefix="/attachments", tags=["transactions"], dependencies=[SignedIn]
)

RECEIPTS_PER_USER = Limit("receipt.user", max_hits=60, window_seconds=60 * 60)

# The body is the file itself, read only after the session and limits are checked.
_FILE_BODY = {
    "requestBody": {
        "required": True,
        "content": {
            MIME_TYPES[kind]: {"schema": {"type": "string", "format": "binary"}}
            for kind in sorted(ATTACHMENT_TYPES)
        },
    }
}


async def limit_receipt_uploads(user: CurrentUser, limiter: Limiter) -> None:
    await limiter.hit(RECEIPTS_PER_USER, str(user.id))


@router.get("", operation_id="transactions_list")
async def list_transactions(
    filters: Annotated[TransactionFilters, Query()], user: CurrentUser, session: DbSession
) -> TransactionPage:
    """Search, filter, sort and page through the user's transactions."""
    return await service.list_transactions(session, user.id, filters)


@router.post(
    "",
    operation_id="transactions_create",
    status_code=status.HTTP_201_CREATED,
    dependencies=[WriteLimit],
)
async def create_transaction(
    body: TransactionCreate, user: CurrentUser, session: DbSession, watch: Watch
) -> TransactionSaved:
    """Save an income or expense typed in by hand, with the budget alerts it set off."""
    return await service.create_transaction(session, user.id, body, watch)


@router.get("/suggestions", operation_id="transactions_suggestions")
async def suggest_descriptions(
    query: Annotated[SuggestionQuery, Query()], user: CurrentUser, session: DbSession
) -> list[SuggestionDetails]:
    """Descriptions matching what has been typed: the user's own, then known merchants."""
    return await service.suggest_descriptions(session, user.id, query)


@router.get("/stats", operation_id="transactions_stats")
async def get_stats(user: CurrentUser, session: DbSession) -> TransactionStats:
    """How many transactions the user has recorded, and over how many months."""
    return await service.get_stats(session, user.id)


@router.patch("/{transaction_id}", operation_id="transactions_update", dependencies=[WriteLimit])
async def update_transaction(
    transaction_id: uuid.UUID,
    body: TransactionUpdate,
    user: CurrentUser,
    session: DbSession,
    watch: Watch,
) -> TransactionSaved:
    """Change the fields that are sent, with the budget alerts the change set off."""
    return await service.update_transaction(session, user.id, transaction_id, body, watch)


@router.delete(
    "/{transaction_id}",
    operation_id="transactions_delete",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[WriteLimit],
)
async def delete_transaction(
    transaction_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> None:
    """Delete a transaction. It can be restored for 30 days."""
    await service.delete_transaction(session, user.id, transaction_id)


@router.post(
    "/{transaction_id}/restore", operation_id="transactions_restore", dependencies=[WriteLimit]
)
async def restore_transaction(
    transaction_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> TransactionDetails:
    """Undo a delete."""
    return await service.restore_transaction(session, user.id, transaction_id)


@router.post(
    "/{transaction_id}/attachment",
    operation_id="transactions_attach_receipt",
    dependencies=[WriteLimit, Depends(limit_receipt_uploads)],
    openapi_extra=_FILE_BODY,
)
async def attach_receipt(
    transaction_id: uuid.UUID,
    request: Request,
    user: CurrentUser,
    session: DbSession,
    storage: Store,
) -> TransactionDetails:
    """Add a receipt or bill: JPEG, PNG, WebP, HEIC or PDF up to 5 MB, sent as the whole body.

    It replaces any receipt the transaction had.
    """
    return await receipts.attach_receipt(
        session, storage, user.id, transaction_id, request.stream()
    )


@router.delete(
    "/{transaction_id}/attachment",
    operation_id="transactions_remove_receipt",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[WriteLimit],
)
async def remove_receipt(
    transaction_id: uuid.UUID, user: CurrentUser, session: DbSession, storage: Store
) -> None:
    """Delete the transaction's receipt. Safe to repeat."""
    await receipts.remove_receipt(session, storage, user.id, transaction_id)


@attachments_router.get(
    "/{attachment_id}",
    operation_id="attachments_download",
    status_code=status.HTTP_302_FOUND,
    response_class=RedirectResponse,
    responses={302: {"description": "Sends the browser to a link that works for 60 seconds"}},
)
async def download_receipt(
    attachment_id: uuid.UUID, user: CurrentUser, session: DbSession, storage: Store
) -> RedirectResponse:
    """Download a receipt."""
    url = await receipts.receipt_download_url(session, storage, user.id, attachment_id)
    return RedirectResponse(url, status_code=status.HTTP_302_FOUND)
