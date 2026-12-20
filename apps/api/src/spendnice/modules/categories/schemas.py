"""Response shapes for categories."""

from pydantic import BaseModel, ConfigDict

from spendnice.modules.categories.registry import TransactionType


class CategoryDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    type: TransactionType
    color_token: str | None
    icon: str
    is_essential: bool
