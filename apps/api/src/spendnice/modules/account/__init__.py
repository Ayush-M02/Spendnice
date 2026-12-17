"""Use cases that span auth, profile and preferences. Those modules must not import this one."""

from spendnice.modules.account.router import router

__all__ = ["router"]
