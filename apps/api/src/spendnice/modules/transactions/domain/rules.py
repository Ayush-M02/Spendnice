"""Which categories and dates a transaction may have (PRODUCT_SPEC.md §5.1)."""

import datetime as dt
from collections.abc import Mapping

from spendnice.core.errors import FieldMessage
from spendnice.core.limits import EARLIEST_TRANSACTION_DATE


def category_problem(category_type: str | None, type_: str) -> Mapping[str, str]:
    """Return a field error unless the category exists (has a type) and it is `type_`."""
    if category_type is None or category_type != type_:
        return {"category_id": FieldMessage.CATEGORY_MISSING}
    return {}


def other_name_problem(takes_name: bool, other_name: str | None) -> Mapping[str, str]:
    """Return a field error if a name is given for a category that doesn't take one."""
    if other_name is not None and not takes_name:
        return {"other_name": FieldMessage.OTHER_NAME_NOT_ALLOWED}
    return {}


def date_problem(day: dt.date, *, today: dt.date) -> Mapping[str, str]:
    """Return a field error unless the date is between 01 Sep 2026 and today."""
    if day > today:
        return {"date": FieldMessage.DATE_IN_FUTURE}
    if day < EARLIEST_TRANSACTION_DATE:
        return {"date": FieldMessage.DATE_TOO_EARLY}
    return {}
