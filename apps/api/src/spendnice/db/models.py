"""Import every model so Alembic's autogenerate can see its table."""

from spendnice.core.rate_limit import RateLimitWindow
from spendnice.db.base import Base

__all__ = ["Base", "RateLimitWindow"]
