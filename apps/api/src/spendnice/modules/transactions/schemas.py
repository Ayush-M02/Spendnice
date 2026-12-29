"""Request and response shapes for transactions."""

import datetime as dt
import uuid
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    computed_field,
    model_validator,
)

from spendnice.core.errors import FieldMessage
from spendnice.core.limits import MAX_PAGE_SIZE, TRANSACTIONS_PAGE_SIZE
from spendnice.core.urls import API_PREFIX
from spendnice.core.validators import OtherName, RupeeAmount, TransactionDate, unset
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
    # Expenses only; an expense without one is UPI. Income has none, so it is ignored there.
    payment_method: PaymentMethod | None = None
    # For Others and Other income only.
    other_name: OtherName | None = None


class TransactionUpdate(BaseModel):
    """Only the fields that are sent change."""

    model_config = _INPUT

    type: TransactionType = unset()
    amount: RupeeAmount = unset()
    category_id: CategoryId = unset()
    date: TransactionDate = unset()
    # Ignored when the transaction is or becomes income, which has none.
    payment_method: PaymentMethod = unset()
    # Null or empty removes it. Moving to a category without names removes it too.
    other_name: OtherName | None = None


class AttachmentDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    mime_type: str
    size_bytes: int

    @computed_field  # type: ignore[prop-decorator]  # pydantic's documented pattern
    @property
    def url(self) -> str:
        """Downloads the file through a link that works for 60 seconds."""
        return f"{API_PREFIX}/attachments/{self.id}"


class TransactionDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    date: dt.date
    type: TransactionType
    category_id: str
    # Always positive; the type gives the sign.
    amount_paise: int
    # None for income.
    payment_method: PaymentMethod | None
    # What an Others or Other income transaction was for, shown in place of the category.
    other_name: str | None
    source: Source
    # The receipt or bill, if one was added.
    attachment: AttachmentDetails | None


class BudgetBreach(BaseModel):
    """A budget that a save just took to its warning threshold or over it, this month."""

    # None for the overall budget.
    category_id: str | None
    state: Literal["near", "over", "repeat"]
    used_percent: int
    # The toast's heading and text, in the person's alert tone.
    title: str
    message: str


class LargeExpenseAlert(BaseModel):
    """The save made an expense of at least the large expense amount, and that alert is on."""

    amount_paise: int
    threshold_paise: int
    title: str
    message: str


class TransactionSaved(TransactionDetails):
    """A saved transaction, and the alerts the save set off (none when alerts are off)."""

    # Most urgent first.
    breaches: list[BudgetBreach]
    large_expense: LargeExpenseAlert | None


class SortOrder(StrEnum):
    NEWEST = "newest"
    OLDEST = "oldest"
    LARGEST = "largest"
    SMALLEST = "smallest"


class TransactionQuery(BaseModel):
    """Filters and sort. The list adds a page; CSV export takes these as they are."""

    model_config = _INPUT

    type: TransactionType | None = None
    category_id: CategoryId | None = None
    payment_method: PaymentMethod | None = None
    source: Source | None = None
    date_from: dt.date | None = None
    date_to: dt.date | None = None
    sort: SortOrder = SortOrder.NEWEST

    @model_validator(mode="after")
    def _range_in_order(self) -> Self:
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError(FieldMessage.DATE_RANGE_REVERSED)
        return self


class TransactionFilters(TransactionQuery):
    page: int = Field(default=1, ge=1, le=10_000)
    page_size: int = Field(default=TRANSACTIONS_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)


class TransactionPage(BaseModel):
    items: list[TransactionDetails]
    total: int
    page: int
    page_size: int


class TransactionStats(BaseModel):
    """For the profile page."""

    transactions_recorded: int
    # Calendar months with at least one transaction.
    months_tracked: int
