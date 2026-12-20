"""CSV export of transactions (PRODUCT_SPEC.md §4.5)."""

import uuid
from decimal import Decimal
from typing import Final

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.audit import ClientInfo, record_audit_event
from spendnice.core.csv_safe import iter_csv
from spendnice.core.dates import format_date
from spendnice.core.logging import get_logger
from spendnice.core.money import paise_to_rupees
from spendnice.modules import profile
from spendnice.modules.categories import CATEGORIES_BY_ID, TransactionType
from spendnice.modules.transactions import (
    PaymentMethod,
    Source,
    TransactionDetails,
    TransactionQuery,
    export_transactions,
)

log = get_logger(__name__)

# Account joins these once accounts exist (after M2).
HEADER: Final = ("Date", "Description", "Category", "Type", "Payment method", "Amount", "Source")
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
    text = _BYTE_ORDER_MARK + "".join(iter_csv([HEADER, *(_row(row) for row in rows)]))
    log.info("exports.transactions_csv", rows=len(rows))
    return f"spendnice-transactions-{today.isoformat()}.csv", text


def _row(transaction: TransactionDetails) -> tuple[object, ...]:
    return (
        format_date(transaction.date),
        transaction.description,
        CATEGORIES_BY_ID[transaction.category_id].name,
        _TYPES[transaction.type],
        _PAYMENT_METHODS[transaction.payment_method],
        _signed_rupees(transaction),
        _SOURCES[transaction.source],
    )


def _signed_rupees(transaction: TransactionDetails) -> Decimal:
    # Money in is positive, money out negative; a transfer moves money between own accounts.
    rupees = paise_to_rupees(transaction.amount_paise)
    return -rupees if transaction.type is TransactionType.EXPENSE else rupees
