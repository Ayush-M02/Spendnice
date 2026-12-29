"""THE category list (DATA_MODEL.md §3). The table and the web's colours and icons follow it.

Changing it needs a migration that changes the `categories` table the same way; a test checks.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Final


class TransactionType(StrEnum):
    INCOME = "income"
    EXPENSE = "expense"
    TRANSFER = "transfer"


@dataclass(frozen=True, slots=True)
class Category:
    id: str
    name: str
    type: TransactionType
    # A `cat-*` design token. Only expense categories have a colour of their own.
    color_token: str | None
    # A Lucide icon name; the web keeps the matching components.
    icon: str
    # Counts towards the emergency fund's "Use my average".
    is_essential: bool
    sort_order: int


_E, _I, _T = TransactionType.EXPENSE, TransactionType.INCOME, TransactionType.TRANSFER

# id, name, type, icon, essential. The order is fixed: expense colours and legends follow it,
# never a category's rank.
_ROWS: Final = (
    ("rent", "Rent & Housing", _E, "house", True),
    ("food", "Food & Dining", _E, "utensils", False),
    ("groc", "Groceries", _E, "shopping-cart", True),
    ("shop", "Shopping", _E, "shopping-bag", False),
    ("trans", "Transportation", _E, "car", True),
    ("util", "Utilities", _E, "zap", True),
    ("ent", "Entertainment", _E, "clapperboard", False),
    ("health", "Healthcare", _E, "heart-pulse", True),
    ("edu", "Education", _E, "graduation-cap", True),
    ("oth", "Others", _E, "shapes", False),
    ("salary", "Salary", _I, "briefcase", False),
    ("freelance", "Freelance", _I, "laptop", False),
    ("interest", "Interest", _I, "percent", False),
    ("refund", "Refund", _I, "undo-2", False),
    ("oinc", "Other income", _I, "circle-plus", False),
    ("xsave", "To savings & investments", _T, "piggy-bank", False),
    ("xcard", "Card bill payment", _T, "credit-card", False),
    ("xcash", "Cash withdrawal", _T, "banknote", False),
    ("xself", "Between own accounts", _T, "arrow-left-right", False),
)

CATEGORIES: Final = tuple(
    Category(
        id=id_,
        name=name,
        type=kind,
        color_token=f"cat-{id_}" if kind is _E else None,
        icon=icon,
        is_essential=essential,
        sort_order=order,
    )
    for order, (id_, name, kind, icon, essential) in enumerate(_ROWS, start=1)
)
CATEGORIES_BY_ID: Final = {category.id: category for category in CATEGORIES}
# A transaction in one of these may carry a name the person typed, shown in place of the
# category's (PRODUCT_SPEC.md §5.1). Budgets and charts still count it here.
NAMED_CATEGORY_IDS: Final = frozenset({"oth", "oinc"})
