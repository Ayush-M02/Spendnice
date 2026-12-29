"""The `transactions` table (DATA_MODEL.md §2)."""

import datetime as dt
import uuid
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    desc,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from spendnice.core.limits import MAX_DESCRIPTION_CHARS, MAX_OTHER_NAME_CHARS
from spendnice.db.base import Base, Timestamps, UuidPrimaryKey, pg_enum
from spendnice.modules.categories import TransactionType


class PaymentMethod(StrEnum):
    UPI = "upi"
    DEBIT_CARD = "debit_card"
    CREDIT_CARD = "credit_card"
    NET_BANKING = "net_banking"
    CASH = "cash"


class Source(StrEnum):
    MANUAL = "manual"
    BANK_UPLOAD = "bank_upload"


class Transaction(UuidPrimaryKey, Timestamps, Base):
    __tablename__ = "transactions"
    __table_args__ = (
        # The category must belong to the transaction's type.
        ForeignKeyConstraint(["category_id", "type"], ["categories.id", "categories.type"]),
        # The same limits as core/limits.py: MAX_TRANSACTION_PAISE, EARLIEST_TRANSACTION_DATE.
        CheckConstraint("amount_paise > 0 AND amount_paise <= 1000000000", name="amount_in_range"),
        CheckConstraint("date >= '2026-09-01'", name="date_not_too_early"),
        # Money coming in has no payment method; money going out always has one.
        CheckConstraint(
            "(type = 'income') = (payment_method IS NULL)", name="payment_method_unless_income"
        ),
        # The same ids as NAMED_CATEGORY_IDS in categories/registry.py.
        CheckConstraint(
            "other_name IS NULL OR category_id IN ('oth', 'oinc')", name="only_others_have_names"
        ),
        Index(
            "ix_transactions_user_id_date_live",
            "user_id",
            desc("date"),
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(None, "user_id", "category_id", "date"),
        Index(None, "user_id", "type", "date"),
        Index(None, "user_id", "date", "amount_paise"),
        # For the daily purge of rows deleted long ago.
        Index(
            "ix_transactions_deleted_at",
            "deleted_at",
            postgresql_where=text("deleted_at IS NOT NULL"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    date: Mapped[dt.date]
    # The bank's text, from a statement import (M5), for duplicate checks. Never shown, and
    # null for a transaction typed in by hand.
    description: Mapped[str | None] = mapped_column(String(MAX_DESCRIPTION_CHARS))
    description_norm: Mapped[str | None] = mapped_column(String(MAX_DESCRIPTION_CHARS))
    type: Mapped[TransactionType] = mapped_column(pg_enum(TransactionType, "transaction_type"))
    category_id: Mapped[str] = mapped_column(Text)
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    # None for income.
    payment_method: Mapped[PaymentMethod | None] = mapped_column(
        pg_enum(PaymentMethod, "payment_method")
    )
    # What an Others or Other income transaction was for, typed by the person and shown in
    # place of the category's name.
    other_name: Mapped[str | None] = mapped_column(String(MAX_OTHER_NAME_CHARS))
    source: Mapped[Source] = mapped_column(pg_enum(Source, "transaction_source"))
    deleted_at: Mapped[dt.datetime | None]
    # Loaded with every query, so a list can say which rows have a receipt.
    attachment: Mapped["Attachment | None"] = relationship(lazy="selectin")


class Attachment(UuidPrimaryKey, Base):
    """A receipt or bill: at most one per transaction, stored privately (SECURITY.md §5)."""

    __tablename__ = "attachments"
    __table_args__ = (
        CheckConstraint("size_bytes > 0", name="size_positive"),
        Index(None, "user_id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), unique=True
    )
    storage_key: Mapped[str] = mapped_column(Text, unique=True)
    # From the file's bytes, never from what the browser said.
    mime_type: Mapped[str] = mapped_column(Text)
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[dt.datetime] = mapped_column(server_default=func.now())
