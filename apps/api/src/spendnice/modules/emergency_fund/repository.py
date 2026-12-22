"""Queries for the emergency fund."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.modules.emergency_fund.domain.calc import FundInputs
from spendnice.modules.emergency_fund.models import EmergencyFund


async def find_inputs(
    session: AsyncSession, user_id: uuid.UUID, *, lock: bool = False
) -> FundInputs | None:
    """Return the saved inputs. `lock` holds the row until the caller's transaction ends."""
    query = select(EmergencyFund).where(EmergencyFund.user_id == user_id)
    row = await session.scalar(query.with_for_update() if lock else query)
    if row is None:
        return None
    return FundInputs(
        essentials_paise=row.essentials_paise,
        target_months=row.target_months,
        current_savings_paise=row.current_savings_paise,
        monthly_contribution_paise=row.monthly_contribution_paise,
    )


async def save_inputs(session: AsyncSession, user_id: uuid.UUID, inputs: FundInputs) -> None:
    values = {
        "essentials_paise": inputs.essentials_paise,
        "target_months": inputs.target_months,
        "current_savings_paise": inputs.current_savings_paise,
        "monthly_contribution_paise": inputs.monthly_contribution_paise,
    }
    # Two first saves at once (two tabs) must not collide on the key.
    await session.execute(
        insert(EmergencyFund)
        .values(user_id=user_id, **values)
        .on_conflict_do_update(
            index_elements=[EmergencyFund.user_id], set_={**values, "updated_at": func.now()}
        )
    )
