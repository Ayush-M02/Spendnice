"""A port for what a save sets off, such as budget alerts.

Transactions cannot import the modules that read them back (alerts reads spending through
this module), so the alerts module implements `WriteWatch` and the app puts it on
`app.state.write_watch`. Without one, saves report nothing.
"""

import uuid
from dataclasses import dataclass, field
from typing import Annotated, Protocol

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.money import Paise
from spendnice.modules.transactions.schemas import BudgetBreach, LargeExpenseAlert


@dataclass(frozen=True, slots=True)
class ExpenseChange:
    """The saved transaction as a live expense before and after the save; None if it was not
    one (new, income, transfer)."""

    before_paise: Paise | None
    after_paise: Paise | None
    category_id: str


@dataclass(frozen=True, slots=True)
class SaveAlerts:
    breaches: list[BudgetBreach] = field(default_factory=list)
    large_expense: LargeExpenseAlert | None = None


class WriteWatch(Protocol):
    async def before(self, session: AsyncSession, user_id: uuid.UUID) -> object:
        """Take what `after` compares with, before the save changes anything."""
        ...

    async def after(
        self, session: AsyncSession, user_id: uuid.UUID, before: object, change: ExpenseChange
    ) -> SaveAlerts:
        """Report what the save set off. Runs after the flush, in the same transaction."""
        ...


class _NoWatch:
    async def before(self, session: AsyncSession, user_id: uuid.UUID) -> object:
        return None

    async def after(
        self, session: AsyncSession, user_id: uuid.UUID, before: object, change: ExpenseChange
    ) -> SaveAlerts:
        return SaveAlerts()


NO_WATCH = _NoWatch()


def _write_watch(request: Request) -> WriteWatch:
    watch: WriteWatch = getattr(request.app.state, "write_watch", NO_WATCH)
    return watch


Watch = Annotated[WriteWatch, Depends(_write_watch)]
