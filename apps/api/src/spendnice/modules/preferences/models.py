"""App preferences. The database holds the defaults, so a new row needs only a user."""

import uuid
from enum import StrEnum

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, SmallInteger, false, text, true
from sqlalchemy.orm import Mapped, mapped_column

from spendnice.db.base import Base, pg_enum


class Theme(StrEnum):
    LIGHT = "light"
    DARK = "dark"
    SYSTEM = "system"


class Preferences(Base):
    __tablename__ = "preferences"
    __table_args__ = (
        CheckConstraint("warn_threshold_pct IN (70, 80, 90)", name="warn_threshold_allowed"),
        CheckConstraint("large_expense_paise > 0", name="large_expense_positive"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    theme: Mapped[Theme] = mapped_column(pg_enum(Theme, "theme"), server_default=Theme.SYSTEM.value)
    alerts_enabled: Mapped[bool] = mapped_column(server_default=true())
    humour_enabled: Mapped[bool] = mapped_column(server_default=true())
    warn_threshold_pct: Mapped[int] = mapped_column(SmallInteger, server_default=text("80"))
    large_expense_alert: Mapped[bool] = mapped_column(server_default=true())
    large_expense_paise: Mapped[int] = mapped_column(BigInteger, server_default=text("500000"))
    email_monthly: Mapped[bool] = mapped_column(server_default=true())
    email_weekly: Mapped[bool] = mapped_column(server_default=false())
    email_product: Mapped[bool] = mapped_column(server_default=false())
