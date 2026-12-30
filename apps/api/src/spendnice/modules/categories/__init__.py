"""The category registry and the `categories` table that mirrors it."""

from spendnice.modules.categories.merchants import KNOWN_MERCHANTS, Merchant
from spendnice.modules.categories.models import CategoryRow
from spendnice.modules.categories.registry import (
    CATEGORIES,
    CATEGORIES_BY_ID,
    NAMED_CATEGORY_IDS,
    Category,
    TransactionType,
)
from spendnice.modules.categories.router import router

__all__ = [
    "CATEGORIES",
    "CATEGORIES_BY_ID",
    "KNOWN_MERCHANTS",
    "NAMED_CATEGORY_IDS",
    "Category",
    "CategoryRow",
    "Merchant",
    "TransactionType",
    "router",
]
