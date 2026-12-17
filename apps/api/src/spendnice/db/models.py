"""Import every model so Alembic's autogenerate can see its table."""

from spendnice.core.audit import AuditEvent
from spendnice.core.rate_limit import RateLimitWindow
from spendnice.db.base import Base
from spendnice.modules.auth.models import AuthToken, SignInAttempts, User, UserSession
from spendnice.modules.preferences.models import Preferences
from spendnice.modules.profile.models import Profile

__all__ = [
    "AuditEvent",
    "AuthToken",
    "Base",
    "Preferences",
    "Profile",
    "RateLimitWindow",
    "SignInAttempts",
    "User",
    "UserSession",
]
