"""Use cases for the emergency fund."""

import uuid
from dataclasses import asdict

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.live_sync import notify_user_changed
from spendnice.core.logging import get_logger
from spendnice.modules import profile, transactions
from spendnice.modules.categories import CATEGORIES_BY_ID, TransactionType
from spendnice.modules.emergency_fund import repository
from spendnice.modules.emergency_fund.domain.calc import (
    DEFAULT_INPUTS,
    FundInputs,
    FundResult,
    fund_result,
)
from spendnice.modules.emergency_fund.domain.essentials import (
    last_full_months,
    suggest_essentials,
)
from spendnice.modules.emergency_fund.schemas import (
    EmergencyFundDetails,
    EmergencyFundUpdate,
    FundResultDetails,
    SuggestedEssentials,
)

log = get_logger(__name__)

_ESSENTIAL_IDS = frozenset(
    category.id
    for category in CATEGORIES_BY_ID.values()
    if category.is_essential and category.type is TransactionType.EXPENSE
)


async def get_fund(session: AsyncSession, user_id: uuid.UUID) -> EmergencyFundDetails:
    """Return the saved inputs, or the defaults, with their result."""
    async with session.begin():
        today = await profile.today_for_user(session, user_id)
        inputs = await repository.find_inputs(session, user_id) or DEFAULT_INPUTS
    return _details(inputs, fund_result(inputs, today=today))


async def save_fund(
    session: AsyncSession, user_id: uuid.UUID, request: EmergencyFundUpdate
) -> EmergencyFundDetails:
    """Save all four inputs. Saving what is already saved changes nothing."""
    inputs = FundInputs(
        essentials_paise=request.essentials,
        target_months=request.target_months,
        current_savings_paise=request.current_savings,
        monthly_contribution_paise=request.monthly_contribution,
    )
    async with session.begin():
        today = await profile.today_for_user(session, user_id)
        changed = await repository.find_inputs(session, user_id, lock=True) != inputs
        if changed:
            await repository.save_inputs(session, user_id, inputs)
            await notify_user_changed(session, user_id)
    if changed:
        log.info("emergency_fund.saved")
    return _details(inputs, fund_result(inputs, today=today))


async def suggest(session: AsyncSession, user_id: uuid.UUID) -> SuggestedEssentials:
    """Return the essentials suggestion from the last three whole months' spending."""
    async with session.begin():
        today = await profile.today_for_user(session, user_id)
        first, last = last_full_months(today)
        totals = await transactions.sum_by_category(
            session, user_id, [(first, last)], only_within_ranges=True
        )
    spent = sum(row.sums[0] for row in totals if row.category_id in _ESSENTIAL_IDS)
    return SuggestedEssentials(
        essentials_paise=suggest_essentials(spent), date_from=first, date_to=last
    )


def _details(inputs: FundInputs, result: FundResult) -> EmergencyFundDetails:
    return EmergencyFundDetails(**asdict(inputs), result=FundResultDetails.model_validate(result))


async def saved_inputs(session: AsyncSession, user_id: uuid.UUID) -> FundInputs | None:
    """Return the four inputs as saved, or None if never saved, for Export my data."""
    async with session.begin():
        return await repository.find_inputs(session, user_id)
