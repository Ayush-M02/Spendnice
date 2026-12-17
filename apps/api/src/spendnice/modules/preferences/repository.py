"""Queries for preferences."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.modules.preferences.models import Preferences, Theme


def add_preferences(session: AsyncSession, user_id: uuid.UUID) -> None:
    session.add(Preferences(user_id=user_id))


async def find_theme(session: AsyncSession, user_id: uuid.UUID) -> Theme | None:
    return await session.scalar(select(Preferences.theme).where(Preferences.user_id == user_id))
