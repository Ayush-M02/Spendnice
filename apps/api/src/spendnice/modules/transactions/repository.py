"""Queries for transactions. Each one is limited to the user it is given."""

import datetime as dt
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import ColumnElement, delete, distinct, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.limits import MAX_EXPORT_ROWS
from spendnice.core.money import Paise
from spendnice.modules.categories import TransactionType
from spendnice.modules.transactions.models import Attachment, Transaction
from spendnice.modules.transactions.schemas import (
    SortOrder,
    TransactionFilters,
    TransactionQuery,
)

# Newest first breaks ties in every order, so pages never shuffle rows that look alike.
_NEWEST = (Transaction.date.desc(), Transaction.created_at.desc(), Transaction.id.desc())
_ORDER = {
    SortOrder.NEWEST: _NEWEST,
    SortOrder.OLDEST: (Transaction.date, Transaction.created_at, Transaction.id),
    SortOrder.LARGEST: (Transaction.amount_paise.desc(), *_NEWEST),
    SortOrder.SMALLEST: (Transaction.amount_paise, *_NEWEST),
}


@dataclass(frozen=True, slots=True)
class CategoryTotals:
    """One category's live transactions, added up over each of the date ranges asked for."""

    type: TransactionType
    category_id: str
    # Over all time, whatever the ranges.
    count: int
    first_date: dt.date
    # In the order of the ranges.
    sums: tuple[Paise, ...]


def _live(user_id: uuid.UUID) -> list[ColumnElement[bool]]:
    return [Transaction.user_id == user_id, Transaction.deleted_at.is_(None)]


def add_transaction(
    session: AsyncSession,
    user_id: uuid.UUID,
    values: dict[str, Any],  # `Any`: columns of different types
) -> Transaction:
    # No receipt yet: saying so spares a lazy load, which async sessions cannot do.
    transaction = Transaction(user_id=user_id, attachment=None, **values)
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
    session: AsyncSession, user_id: uuid.UUID, filters: TransactionFilters
) -> tuple[Sequence[Transaction], int]:
    """Return one page of matching transactions and how many match in all."""
    where = [*_live(user_id), *_filter_clauses(filters)]
    total = await session.scalar(select(func.count()).select_from(Transaction).where(*where))
    rows = await session.scalars(
        select(Transaction)
        .where(*where)
        .order_by(*_ORDER[filters.sort])
        .offset((filters.page - 1) * filters.page_size)
        .limit(filters.page_size)
    )
    return rows.all(), total or 0


async def list_all_transactions(
    session: AsyncSession, user_id: uuid.UUID, query: TransactionQuery
) -> Sequence[Transaction]:
    """Return every matching transaction, in the query's order, for an export."""
    rows = await session.scalars(
        select(Transaction)
        .where(*_live(user_id), *_filter_clauses(query))
        .order_by(*_ORDER[query.sort])
        # One more than allowed, to tell that there are too many.
        .limit(MAX_EXPORT_ROWS + 1)
    )
    return rows.all()


def _filter_clauses(filters: TransactionQuery) -> list[ColumnElement[bool]]:
    clauses: list[ColumnElement[bool]] = []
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


async def sum_by_category(
    session: AsyncSession,
    user_id: uuid.UUID,
    ranges: Sequence[tuple[dt.date, dt.date]],
    *,
    only_within_ranges: bool = False,
) -> list[CategoryTotals]:
    """Add up each category the user has used, over date ranges that include both their days."""
    sums = [
        func.coalesce(
            func.sum(Transaction.amount_paise).filter(Transaction.date.between(first, last)), 0
        )
        for first, last in ranges
    ]
    rows = await session.execute(
        select(
            Transaction.type,
            Transaction.category_id,
            func.count(),
            func.min(Transaction.date),
            *sums,
        )
        .where(
            *_live(user_id),
            *(
                [or_(*(Transaction.date.between(first, last) for first, last in ranges))]
                if only_within_ranges
                else []
            ),
        )
        .group_by(Transaction.type, Transaction.category_id)
    )
    # Postgres adds bigints up as `numeric`, which arrives as an exact Decimal.
    return [
        CategoryTotals(type_, category_id, count, first_date, tuple(int(total) for total in totals))
        for type_, category_id, count, first_date, *totals in rows
    ]


async def has_transactions(session: AsyncSession, user_id: uuid.UUID) -> bool:
    found = await session.scalar(select(Transaction.id).where(*_live(user_id)).limit(1))
    return found is not None


async def purge_deleted(
    session: AsyncSession, *, deleted_before: dt.datetime
) -> tuple[int, Sequence[str]]:
    """Delete, for everyone, transactions deleted before the cut-off, with their receipts.

    Returns how many went and the storage keys of their receipts, to delete after the commit.
    """
    expired = Transaction.deleted_at < deleted_before
    keys = (
        await session.scalars(
            select(Attachment.storage_key)
            .join(Transaction, Attachment.transaction_id == Transaction.id)
            .where(expired)
        )
    ).all()
    deleted = await session.scalars(delete(Transaction).where(expired).returning(Transaction.id))
    return len(deleted.all()), keys


async def find_attachment(
    session: AsyncSession, user_id: uuid.UUID, attachment_id: uuid.UUID
) -> tuple[Attachment, dt.date] | None:
    """Return the user's receipt and its transaction's date, if that transaction is live."""
    row = (
        await session.execute(
            select(Attachment, Transaction.date)
            .join(Transaction, Attachment.transaction_id == Transaction.id)
            .where(Attachment.id == attachment_id, *_live(user_id))
        )
    ).one_or_none()
    return (row[0], row[1]) if row else None


async def lock_receipts(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Let one of the user's receipt saves run at a time, until the transaction ends."""
    await session.execute(
        select(func.pg_advisory_xact_lock(func.hashtextextended(str(user_id), 0)))
    )


async def receipt_bytes(
    session: AsyncSession, user_id: uuid.UUID, *, excluding_transaction: uuid.UUID
) -> int:
    """Add up the user's receipts, leaving out the one about to be replaced."""
    total = await session.scalar(
        select(func.coalesce(func.sum(Attachment.size_bytes), 0)).where(
            Attachment.user_id == user_id, Attachment.transaction_id != excluding_transaction
        )
    )
    return int(total or 0)


async def swap_attachment(
    session: AsyncSession, user_id: uuid.UUID, transaction: Transaction, new: Attachment | None
) -> str | None:
    """Put `new` (or nothing) in place of the transaction's receipt; return the old key."""
    old = transaction.attachment
    if old is not None:
        await session.delete(old)
        # The old row must go before the new one, which takes its unique transaction_id.
        await session.flush()
    if new is not None:
        new.user_id = user_id
        new.transaction_id = transaction.id
        session.add(new)
    transaction.attachment = new
    return old.storage_key if old else None
