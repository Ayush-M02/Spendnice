"""The emergency fund calculator: its four inputs, its result and the essentials suggestion."""

from spendnice.modules.emergency_fund.domain.calc import FundInputs
from spendnice.modules.emergency_fund.router import router
from spendnice.modules.emergency_fund.service import saved_inputs

__all__ = ["FundInputs", "router", "saved_inputs"]
