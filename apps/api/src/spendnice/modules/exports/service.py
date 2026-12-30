"""CSV export of transactions (PRODUCT_SPEC.md §4.5) and Export my data (§7)."""

import asyncio
import io
import uuid
import zipfile
from decimal import Decimal
from typing import Final

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.audit import ClientInfo, list_user_events, record_audit_event
from spendnice.core.csv_safe import iter_csv
from spendnice.core.dates import format_date, utc_now
from spendnice.core.logging import get_logger
from spendnice.core.money import paise_to_rupees
from spendnice.modules import budgets, emergency_fund, preferences, profile
from spendnice.modules.auth import SignedInUser, account_record, require_current_password
from spendnice.modules.categories import CATEGORIES_BY_ID, TransactionType
from spendnice.modules.exports.schemas import MyData, MyDataRequest
from spendnice.modules.transactions import (
    PaymentMethod,
    Source,
    TransactionDetails,
    TransactionQuery,
    export_transactions,
)

log = get_logger(__name__)

# Account joins these once accounts exist (after M2).
HEADER: Final = ("Date", "Category", "Type", "Payment method", "Amount", "Source")
_TYPES: Final = {
    TransactionType.INCOME: "Income",
    TransactionType.EXPENSE: "Expense",
    TransactionType.TRANSFER: "Transfer",
}
_PAYMENT_METHODS: Final = {
    PaymentMethod.UPI: "UPI",
    PaymentMethod.DEBIT_CARD: "Debit card",
    PaymentMethod.CREDIT_CARD: "Credit card",
    PaymentMethod.NET_BANKING: "Net banking",
    PaymentMethod.CASH: "Cash",
}
_SOURCES: Final = {Source.MANUAL: "Manual", Source.BANK_UPLOAD: "Bank upload"}
# Excel opens a CSV as UTF-8 (₹, Café) only when it starts with this mark.
_BYTE_ORDER_MARK = "\ufeff"


async def transactions_csv(
    session: AsyncSession, user_id: uuid.UUID, query: TransactionQuery, *, client: ClientInfo
) -> tuple[str, str]:
    """Return the file name and the CSV text of the transactions matching the query."""
    rows = await export_transactions(session, user_id, query)
    async with session.begin():
        today = await profile.today_for_user(session, user_id)
        # Exports are security events (SECURITY.md §12): counts only, never the data.
        record_audit_event(
            session,
            "data.exported",
            client=client,
            user_id=user_id,
            details={"kind": "transactions_csv", "rows": len(rows)},
        )
    text = await asyncio.to_thread(_csv_text, rows)
    log.info("exports.transactions_csv", rows=len(rows))
    return f"spendnice-transactions-{today.isoformat()}.csv", text


async def my_data_zip(
    session: AsyncSession, user: SignedInUser, request: MyDataRequest, *, client: ClientInfo
) -> tuple[str, bytes]:
    """Return the file name and a ZIP of everything held about the user, after the password.

    The ZIP holds `spendnice-data.json` (all of it) and `transactions.csv` (as in the list).
    """
    await require_current_password(session, user.id, request.current_password)
    rows = await export_transactions(session, user.id, TransactionQuery())
    data = MyData(
        exported_at=utc_now(),
        account=await account_record(session, user.id),
        profile=await profile.profile_record(session, user.id),
        preferences=await preferences.get_preferences(session, user.id),
        transactions=rows,
        budgets=await budgets.budget_history(session, user.id),
        emergency_fund=await emergency_fund.saved_inputs(session, user.id),
        security_events=await list_user_events(session, user.id),
    )
    async with session.begin():
        today = await profile.today_for_user(session, user.id)
        record_audit_event(
            session,
            "data.exported",
            client=client,
            user_id=user.id,
            details={"kind": "my_data", "rows": len(rows)},
        )
    archive = await asyncio.to_thread(_zip, data, rows)
    log.info("exports.my_data", rows=len(rows))
    return f"spendnice-data-{today.isoformat()}.zip", archive


def _zip(data: MyData, rows: list[TransactionDetails]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("spendnice-data.json", data.model_dump_json(indent=2))
        archive.writestr("transactions.csv", _csv_text(rows))
    return buffer.getvalue()


def _csv_text(rows: list[TransactionDetails]) -> str:
    return _BYTE_ORDER_MARK + "".join(iter_csv([HEADER, *(_row(row) for row in rows)]))


def _row(transaction: TransactionDetails) -> tuple[object, ...]:
    return (
        format_date(transaction.date),
        transaction.other_name or CATEGORIES_BY_ID[transaction.category_id].name,
        _TYPES[transaction.type],
        _PAYMENT_METHODS[transaction.payment_method] if transaction.payment_method else "",
        _signed_rupees(transaction),
        _SOURCES[transaction.source],
    )


def _signed_rupees(transaction: TransactionDetails) -> Decimal:
    # Money in is positive, money out negative; a transfer moves money between own accounts.
    rupees = paise_to_rupees(transaction.amount_paise)
    return -rupees if transaction.type is TransactionType.EXPENSE else rupees
