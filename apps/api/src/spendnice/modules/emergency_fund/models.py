"""The calculator's inputs, one row per user. No row yet means the defaults."""

import datetime as dt
import uuid

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, SmallInteger, func, text
from sqlalchemy.orm import Mapped, mapped_column

from spendnice.db.base import Base


class EmergencyFund(Base):
    __tablename__ = "emergency_funds"
    __table_args__ = (
        CheckConstraint("target_months IN (3, 6, 9, 12)", name="target_months_allowed"),
        CheckConstraint(
            "essentials_paise >= 0 AND current_savings_paise >= 0"
            " AND monthly_contribution_paise >= 0",
            name="amounts_not_negative",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    essentials_paise: Mapped[int] = mapped_column(BigInteger)
    target_months: Mapped[int] = mapped_column(SmallInteger, server_default=text("6"))
    current_savings_paise: Mapped[int] = mapped_column(BigInteger)
    monthly_contribution_paise: Mapped[int] = mapped_column(BigInteger)
    updated_at: Mapped[dt.datetime] = mapped_column(server_default=func.now())
