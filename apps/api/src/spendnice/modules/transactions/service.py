"""Use cases for transactions."""

import datetime as dt
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.dates import utc_now
from spendnice.core.db import SessionFactory
from spendnice.core.errors import NotFoundError, ValidationError
from spendnice.core.limits import DELETED_TRANSACTION_RETENTION, MAX_SUGGESTIONS
from spendnice.core.live_sync import notify_user_changed
from spendnice.core.logging import get_logger
from spendnice.core.money import Paise
from spendnice.core.storage import Storage, delete_unused
from spendnice.modules import profile
from spendnice.modules.categories import CATEGORIES_BY_ID, KNOWN_MERCHANTS, TransactionType
from spendnice.modules.transactions import repository
from spendnice.modules.transactions.domain.normalise import normalise_description
from spendnice.modules.transactions.domain.rules import category_problem, date_problem
from spendnice.modules.transactions.domain.suggestions import Suggestion, pick_suggestions
from spendnice.modules.transactions.models import PaymentMethod, Source, Transaction
from spendnice.modules.transactions.schemas import (
    SuggestionDetails,
    SuggestionQuery,
    TransactionCreate,
    TransactionDetails,
    TransactionFilters,
    TransactionPage,
    TransactionQuery,
    TransactionSaved,
    TransactionStats,
    TransactionUpdate,
)
from spendnice.modules.transactions.watch import ExpenseChange, SaveAlerts, WriteWatch

log = get_logger(__name__)

# Built-in merchants as suggestions. They are all expenses.
_MERCHANTS = tuple(Suggestion(m.name, m.category_id) for m in KNOWN_MERCHANTS)
# The person's own matches to consider before repeats are dropped.
_HISTORY_ROWS = 50


@dataclass(frozen=True, slots=True)
class NewTransaction:
    """A transaction to record without a form: the demo seed now, statement imports in M5."""

    date: dt.date
    description: str
    type: TransactionType
    category_id: str
    amount_paise: Paise
    payment_method: PaymentMethod


async def create_transaction(
    session: AsyncSession, user_id: uuid.UUID, request: TransactionCreate, watch: WriteWatch
) -> TransactionSaved:
    """Save one transaction typed in by hand, with the alerts it sets off."""
    entry = NewTransaction(
        date=request.date,
        description=request.description,
        type=request.type,
        category_id=request.category_id,
        amount_paise=request.amount,
        payment_method=request.payment_method,
    )
    async with session.begin():
        today = await profile.today_for_user(session, user_id)
        before = await watch.before(session, user_id)
        transaction = _add(session, user_id, entry, source=Source.MANUAL, today=today)
        await session.flush()
        alerts = await watch.after(
            session,
            user_id,
            before,
            ExpenseChange(None, _as_expense(transaction), transaction.category_id),
        )
        details = _saved(transaction, alerts)
        await notify_user_changed(session, user_id)
    log.info("transaction.created", transaction_id=str(details.id))
    return details


async def record_transactions(
    session: AsyncSession, user_id: uuid.UUID, entries: Sequence[NewTransaction], *, source: Source
) -> None:
    """Save transactions in the caller's database transaction, with the same rules as a form."""
    today = await profile.today_for_user(session, user_id)
    for entry in entries:
        _add(session, user_id, entry, source=source, today=today)
    await notify_user_changed(session, user_id)


def _add(
    session: AsyncSession,
    user_id: uuid.UUID,
    entry: NewTransaction,
    *,
    source: Source,
    today: dt.date,
) -> Transaction:
    _refuse(
        {
            **category_problem(_category_type(entry.category_id), entry.type),
            **date_problem(entry.date, today=today),
        }
    )
    return repository.add_transaction(
        session,
        user_id,
        {
            **asdict(entry),
            "description_norm": normalise_description(entry.description),
            "source": source,
        },
    )


async def list_transactions(
    session: AsyncSession, user_id: uuid.UUID, filters: TransactionFilters
) -> TransactionPage:
    """Return one page of the user's transactions that match the filters."""
    async with session.begin():
        return await find_page(session, user_id, filters)


async def find_page(
    session: AsyncSession, user_id: uuid.UUID, filters: TransactionFilters
) -> TransactionPage:
    """Return one page of matching transactions, inside the caller's database transaction."""
    term = normalise_description(filters.q) if filters.q else None
    if filters.q and not term:
        # Only a reference number or separators, which descriptions never keep: nothing matches.
        return TransactionPage(items=[], total=0, page=filters.page, page_size=filters.page_size)
    rows, total = await repository.list_transactions(session, user_id, filters, term=term)
    items = [TransactionDetails.model_validate(row) for row in rows]
    return TransactionPage(items=items, total=total, page=filters.page, page_size=filters.page_size)


async def update_transaction(
    session: AsyncSession,
    user_id: uuid.UUID,
    transaction_id: uuid.UUID,
    request: TransactionUpdate,
    watch: WriteWatch,
) -> TransactionSaved:
    """Change the fields that were sent. Editing may also make a transaction a transfer."""
    changes: dict[str, Any] = request.model_dump(exclude_unset=True)  # `Any`: mixed types
    async with session.begin():
        transaction = await find_live(session, user_id, transaction_id)
        # Before anything is set: a later query would flush the edit first.
        before = await watch.before(session, user_id)
        was_expense = _as_expense(transaction)
        problems: dict[str, str] = {}
        if {"type", "category_id"} & changes.keys():
            category_id = changes.get("category_id", transaction.category_id)
            type_ = changes.get("type", transaction.type)
            problems |= category_problem(_category_type(category_id), type_)
        if "date" in changes:
            today = await profile.today_for_user(session, user_id)
            problems |= date_problem(changes["date"], today=today)
        _refuse(problems)
        if "amount" in changes:
            changes["amount_paise"] = changes.pop("amount")
        if "description" in changes:
            changes["description_norm"] = normalise_description(changes["description"])
        for field, value in changes.items():
            setattr(transaction, field, value)
        await session.flush()
        alerts = await watch.after(
            session,
            user_id,
            before,
            ExpenseChange(was_expense, _as_expense(transaction), transaction.category_id),
        )
        details = _saved(transaction, alerts)
        if changes:
            await notify_user_changed(session, user_id)
    log.info("transaction.updated", transaction_id=str(transaction_id), fields=sorted(changes))
    return details


async def delete_transaction(
    session: AsyncSession, user_id: uuid.UUID, transaction_id: uuid.UUID
) -> None:
    """Hide a transaction, so Undo can bring it back. Safe to repeat."""
    async with session.begin():
        transaction = await repository.find_transaction(
            session, user_id, transaction_id, deleted=False
        )
        if transaction is None:
            # Already deleted is fine; never existed (or someone else's) is not.
            await _find(session, user_id, transaction_id, deleted=True)
            return
        transaction.deleted_at = utc_now()
        await notify_user_changed(session, user_id)
    log.info("transaction.deleted", transaction_id=str(transaction_id))


async def restore_transaction(
    session: AsyncSession, user_id: uuid.UUID, transaction_id: uuid.UUID
) -> TransactionDetails:
    """Bring back a deleted transaction (Undo). Safe to repeat."""
    async with session.begin():
        transaction = await repository.find_transaction(
            session, user_id, transaction_id, deleted=True
        )
        if transaction is None:
            transaction = await find_live(session, user_id, transaction_id)
        else:
            transaction.deleted_at = None
            await notify_user_changed(session, user_id)
            log.info("transaction.restored", transaction_id=str(transaction_id))
        await session.flush()
        return TransactionDetails.model_validate(transaction)


async def suggest_descriptions(
    session: AsyncSession, user_id: uuid.UUID, query: SuggestionQuery
) -> list[SuggestionDetails]:
    """Return descriptions matching what the person has typed, with a category for each."""
    term = normalise_description(query.q)
    if not term:
        return []
    async with session.begin():
        past = await repository.find_past_descriptions(
            session, user_id, query.type, term, limit=_HISTORY_ROWS
        )
    merchants = _MERCHANTS if query.type is TransactionType.EXPENSE else ()
    picked = pick_suggestions(
        term,
        history=[Suggestion(description, category) for description, category in past],
        merchants=merchants,
        limit=MAX_SUGGESTIONS,
    )
    return [SuggestionDetails.model_validate(suggestion) for suggestion in picked]


async def get_stats(session: AsyncSession, user_id: uuid.UUID) -> TransactionStats:
    """Return the counts shown on the profile."""
    async with session.begin():
        recorded, months = await repository.count_transactions(session, user_id)
    return TransactionStats(transactions_recorded=recorded, months_tracked=months)


async def has_transactions(session: AsyncSession, user_id: uuid.UUID) -> bool:
    """Say whether the user has any transaction, in the caller's database transaction."""
    return await repository.has_transactions(session, user_id)


async def export_transactions(
    session: AsyncSession, user_id: uuid.UUID, query: TransactionQuery
) -> list[TransactionDetails]:
    """Return every transaction matching the query, for a download."""
    term = normalise_description(query.q) if query.q else None
    if query.q and not term:
        return []
    async with session.begin():
        rows = await repository.list_all_transactions(session, user_id, query, term=term)
        return [TransactionDetails.model_validate(row) for row in rows]


async def purge_deleted_transactions(
    session_factory: SessionFactory, storage: Storage, *, now: dt.datetime
) -> int:
    """Delete for good transactions deleted longer ago than Undo allows, with their receipts.

    Returns how many transactions went.
    """
    async with session_factory() as session, session.begin():
        purged, keys = await repository.purge_deleted(
            session, deleted_before=now - DELETED_TRANSACTION_RETENTION
        )
    for key in keys:
        await delete_unused(storage, key, event="transactions.purged_receipt_not_deleted")
    return purged


def _as_expense(transaction: Transaction) -> Paise | None:
    return transaction.amount_paise if transaction.type is TransactionType.EXPENSE else None


def _saved(transaction: Transaction, alerts: SaveAlerts) -> TransactionSaved:
    details = TransactionDetails.model_validate(transaction)
    fields = {name: getattr(details, name) for name in TransactionDetails.model_fields}
    return TransactionSaved(**fields, breaches=alerts.breaches, large_expense=alerts.large_expense)


def _category_type(category_id: str) -> TransactionType | None:
    category = CATEGORIES_BY_ID.get(category_id)
    return category.type if category else None


def _refuse(problems: Mapping[str, str]) -> None:
    if problems:
        raise ValidationError("transaction refused", field_errors=problems)


async def find_live(
    session: AsyncSession, user_id: uuid.UUID, transaction_id: uuid.UUID
) -> Transaction:
    """Return the user's live transaction, locked for a change, or raise `NotFoundError`."""
    return await _find(session, user_id, transaction_id, deleted=False)


async def _find(
    session: AsyncSession, user_id: uuid.UUID, transaction_id: uuid.UUID, *, deleted: bool
) -> Transaction:
    transaction = await repository.find_transaction(
        session, user_id, transaction_id, deleted=deleted
    )
    if transaction is None:
        raise NotFoundError("no such transaction")
    return transaction
