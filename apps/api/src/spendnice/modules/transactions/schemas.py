"""Request and response shapes for transactions."""

import datetime as dt
import uuid
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from spendnice.core.errors import FieldMessage
from spendnice.core.limits import MAX_PAGE_SIZE, MAX_SEARCH_CHARS, TRANSACTIONS_PAGE_SIZE
from spendnice.core.validators import Description, RupeeAmount, TransactionDate, unset
from spendnice.modules.categories import TransactionType
from spendnice.modules.transactions.models import PaymentMethod, Source

_INPUT = ConfigDict(extra="forbid", str_strip_whitespace=True)
# Category ids are short registry keys; anything longer is not one.
type CategoryId = Annotated[str, StringConstraints(max_length=20)]

# Manual entry offers Income and Expense; Transfer comes from imports and edits.
type ManualType = Literal[TransactionType.INCOME, TransactionType.EXPENSE]


class TransactionCreate(BaseModel):
    model_config = _INPUT

    type: ManualType = TransactionType.EXPENSE
    amount: RupeeAmount
    category_id: CategoryId
    date: TransactionDate
    description: Description
    payment_method: PaymentMethod = PaymentMethod.UPI


class TransactionUpdate(BaseModel):
    """Only the fields that are sent change."""

    model_config = _INPUT

    type: TransactionType = unset()
    amount: RupeeAmount = unset()
    category_id: CategoryId = unset()
    date: TransactionDate = unset()
    description: Description = unset()
    payment_method: PaymentMethod = unset()


class TransactionDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    date: dt.date
    description: str
    type: TransactionType
    category_id: str
    # Always positive; the type gives the sign.
    amount_paise: int
    payment_method: PaymentMethod
    source: Source


class SortOrder(StrEnum):
    NEWEST = "newest"
    OLDEST = "oldest"
    LARGEST = "largest"
    SMALLEST = "smallest"


class TransactionFilters(BaseModel):
    """Search, filters, sort and page for the list. CSV export takes the same filters."""

    model_config = _INPUT

    q: str | None = Field(default=None, max_length=MAX_SEARCH_CHARS)
    type: TransactionType | None = None
    category_id: CategoryId | None = None
    payment_method: PaymentMethod | None = None
    source: Source | None = None
    date_from: dt.date | None = None
    date_to: dt.date | None = None
    sort: SortOrder = SortOrder.NEWEST
    page: int = Field(default=1, ge=1, le=10_000)
    page_size: int = Field(default=TRANSACTIONS_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)

    @model_validator(mode="after")
    def _range_in_order(self) -> Self:
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError(FieldMessage.DATE_RANGE_REVERSED)
        return self


class TransactionPage(BaseModel):
    items: list[TransactionDetails]
    total: int
    page: int
    page_size: int


class SuggestionQuery(BaseModel):
    model_config = _INPUT

    q: str = Field(min_length=1, max_length=MAX_SEARCH_CHARS)
    type: ManualType = TransactionType.EXPENSE


class SuggestionDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    description: str
    category_id: str


class TransactionStats(BaseModel):
    """For the profile page."""

    transactions_recorded: int
    # Calendar months with at least one transaction.
    months_tracked: int
