"""The signed-in user's transactions."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from spendnice.core.db import DbSession
from spendnice.modules.auth import CurrentUser, SignedIn, WriteLimit
from spendnice.modules.transactions import service
from spendnice.modules.transactions.schemas import (
    SuggestionDetails,
    SuggestionQuery,
    TransactionCreate,
    TransactionDetails,
    TransactionFilters,
    TransactionPage,
    TransactionStats,
    TransactionUpdate,
)

router = APIRouter(prefix="/transactions", tags=["transactions"], dependencies=[SignedIn])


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
    body: TransactionCreate, user: CurrentUser, session: DbSession
) -> TransactionDetails:
    """Save an income or expense typed in by hand."""
    return await service.create_transaction(session, user.id, body)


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
    transaction_id: uuid.UUID, body: TransactionUpdate, user: CurrentUser, session: DbSession
) -> TransactionDetails:
    """Change the fields that are sent."""
    return await service.update_transaction(session, user.id, transaction_id, body)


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
