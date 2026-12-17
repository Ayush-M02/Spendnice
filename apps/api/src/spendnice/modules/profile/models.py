"""Personal details."""

import uuid
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from spendnice.core.limits import MAX_CITY_CHARS, MAX_FULL_NAME_CHARS
from spendnice.db.base import Base, Timestamps, pg_enum


class HouseholdType(StrEnum):
    COLLEGE_STUDENT = "college_student"
    YOUNG_PROFESSIONAL = "young_professional"
    MARRIED_COUPLE = "married_couple"
    FAMILY = "family"
    FREELANCER = "freelancer"


class Profile(Timestamps, Base):
    __tablename__ = "profiles"
    __table_args__ = (CheckConstraint(r"phone ~ '^[6-9]\d{9}$'", name="phone_is_indian_mobile"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    full_name: Mapped[str] = mapped_column(String(MAX_FULL_NAME_CHARS))
    phone: Mapped[str | None] = mapped_column(String(10))
    city: Mapped[str | None] = mapped_column(String(MAX_CITY_CHARS))
    # Null until the person picks one: sign-up does not ask.
    household_type: Mapped[HouseholdType | None] = mapped_column(
        pg_enum(HouseholdType, "household_type")
    )
    photo_key: Mapped[str | None] = mapped_column(Text)
    timezone: Mapped[str] = mapped_column(Text, server_default="Asia/Kolkata")
