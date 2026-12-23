"""Import every model so Alembic's autogenerate can see its table."""

from spendnice.core.audit import AuditEvent
from spendnice.core.rate_limit import RateLimitWindow
from spendnice.db.base import Base
from spendnice.modules.auth.models import AuthToken, SignInAttempts, User, UserSession
from spendnice.modules.budgets.models import (
    CategoryBudgetChange,
    CategoryPeriodChange,
    OverallBudgetChange,
)
from spendnice.modules.categories.models import CategoryRow
from spendnice.modules.emergency_fund.models import EmergencyFund
from spendnice.modules.preferences.models import Preferences
from spendnice.modules.profile.models import Profile
from spendnice.modules.transactions.models import Attachment, Transaction

__all__ = [
    "Attachment",
    "AuditEvent",
    "AuthToken",
    "Base",
    "CategoryBudgetChange",
    "CategoryPeriodChange",
    "CategoryRow",
    "EmergencyFund",
    "OverallBudgetChange",
    "Preferences",
    "Profile",
    "RateLimitWindow",
    "SignInAttempts",
    "Transaction",
    "User",
    "UserSession",
]
