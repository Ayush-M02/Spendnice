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
    String,
    Text,
    desc,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from spendnice.core.limits import MAX_DESCRIPTION_CHARS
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
        Index(
            "ix_transactions_user_id_date_live",
            "user_id",
            desc("date"),
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(None, "user_id", "category_id", "date"),
        Index(None, "user_id", "type", "date"),
        Index(None, "user_id", "date", "amount_paise"),
        Index(
            "ix_transactions_description_norm_trgm",
            "description_norm",
            postgresql_using="gin",
            postgresql_ops={"description_norm": "gin_trgm_ops"},
        ),
        # For the daily purge of rows deleted long ago.
        Index(
            "ix_transactions_deleted_at",
            "deleted_at",
            postgresql_where=text("deleted_at IS NOT NULL"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    date: Mapped[dt.date]
    description: Mapped[str] = mapped_column(String(MAX_DESCRIPTION_CHARS))
    description_norm: Mapped[str] = mapped_column(String(MAX_DESCRIPTION_CHARS))
    type: Mapped[TransactionType] = mapped_column(pg_enum(TransactionType, "transaction_type"))
    category_id: Mapped[str] = mapped_column(Text)
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    payment_method: Mapped[PaymentMethod] = mapped_column(pg_enum(PaymentMethod, "payment_method"))
    source: Mapped[Source] = mapped_column(pg_enum(Source, "transaction_source"))
    deleted_at: Mapped[dt.datetime | None]
