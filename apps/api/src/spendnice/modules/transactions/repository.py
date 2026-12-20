"""Queries for transactions. Each one is limited to the user it is given."""

import datetime as dt
import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import ColumnElement, delete, distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.modules.categories import TransactionType
from spendnice.modules.transactions.models import Transaction
from spendnice.modules.transactions.schemas import SortOrder, TransactionFilters

# Newest first breaks ties in every order, so pages never shuffle rows that look alike.
_NEWEST = (Transaction.date.desc(), Transaction.created_at.desc(), Transaction.id.desc())
_ORDER = {
    SortOrder.NEWEST: _NEWEST,
    SortOrder.OLDEST: (Transaction.date, Transaction.created_at, Transaction.id),
    SortOrder.LARGEST: (Transaction.amount_paise.desc(), *_NEWEST),
    SortOrder.SMALLEST: (Transaction.amount_paise, *_NEWEST),
}


def _live(user_id: uuid.UUID) -> list[ColumnElement[bool]]:
    return [Transaction.user_id == user_id, Transaction.deleted_at.is_(None)]


def add_transaction(
    session: AsyncSession,
    user_id: uuid.UUID,
    values: dict[str, Any],  # `Any`: columns of different types
) -> Transaction:
    transaction = Transaction(user_id=user_id, **values)
    session.add(transaction)
    return transaction


async def find_transaction(
    session: AsyncSession, user_id: uuid.UUID, transaction_id: uuid.UUID, *, deleted: bool
) -> Transaction | None:
    """Return the user's transaction, locked for a change. `deleted` picks deleted or live."""
    deleted_clause = (
        Transaction.deleted_at.is_not(None) if deleted else Transaction.deleted_at.is_(None)
    )
    return await session.scalar(
        select(Transaction)
        .where(Transaction.user_id == user_id, Transaction.id == transaction_id, deleted_clause)
        .with_for_update()
    )


async def list_transactions(
    session: AsyncSession, user_id: uuid.UUID, filters: TransactionFilters, *, term: str | None
) -> tuple[Sequence[Transaction], int]:
    """Return one page of matching transactions and how many match in all."""
    where = [*_live(user_id), *_filter_clauses(filters, term)]
    total = await session.scalar(select(func.count()).select_from(Transaction).where(*where))
    rows = await session.scalars(
        select(Transaction)
        .where(*where)
        .order_by(*_ORDER[filters.sort])
        .offset((filters.page - 1) * filters.page_size)
        .limit(filters.page_size)
    )
    return rows.all(), total or 0


def _filter_clauses(filters: TransactionFilters, term: str | None) -> list[ColumnElement[bool]]:
    clauses: list[ColumnElement[bool]] = []
    if term:
        # Escaped, so % and _ in a search are plain characters. Uses the trigram index.
        clauses.append(Transaction.description_norm.contains(term, autoescape=True))
    if filters.type is not None:
        clauses.append(Transaction.type == filters.type)
    if filters.category_id is not None:
        clauses.append(Transaction.category_id == filters.category_id)
    if filters.payment_method is not None:
        clauses.append(Transaction.payment_method == filters.payment_method)
    if filters.source is not None:
        clauses.append(Transaction.source == filters.source)
    if filters.date_from is not None:
        clauses.append(Transaction.date >= filters.date_from)
    if filters.date_to is not None:
        clauses.append(Transaction.date <= filters.date_to)
    return clauses


async def find_past_descriptions(
    session: AsyncSession, user_id: uuid.UUID, type_: TransactionType, term: str, *, limit: int
) -> Sequence[tuple[str, str]]:
    """Return (description, category id) of matching transactions, newest first."""
    rows = await session.execute(
        select(Transaction.description, Transaction.category_id)
        .where(
            *_live(user_id),
            Transaction.type == type_,
            Transaction.description_norm.contains(term, autoescape=True),
        )
        .order_by(*_NEWEST)
        .limit(limit)
    )
    return [(row.description, row.category_id) for row in rows]


async def count_transactions(session: AsyncSession, user_id: uuid.UUID) -> tuple[int, int]:
    """Return how many live transactions the user has, and in how many calendar months."""
    row = (
        await session.execute(
            select(
                func.count(), func.count(distinct(func.date_trunc("month", Transaction.date)))
            ).where(*_live(user_id))
        )
    ).one()
    return row[0], row[1]


async def has_transactions(session: AsyncSession, user_id: uuid.UUID) -> bool:
    found = await session.scalar(select(Transaction.id).where(*_live(user_id)).limit(1))
    return found is not None


async def purge_deleted(session: AsyncSession, *, deleted_before: dt.datetime) -> int:
    """Delete, for everyone, transactions deleted before the cut-off. Returns how many."""
    deleted = await session.scalars(
        delete(Transaction).where(Transaction.deleted_at < deleted_before).returning(Transaction.id)
    )
    return len(deleted.all())
