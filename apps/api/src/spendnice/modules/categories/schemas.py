"""Response shapes for categories."""

from pydantic import BaseModel, ConfigDict, computed_field

from spendnice.modules.categories.registry import NAMED_CATEGORY_IDS, TransactionType


class CategoryDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    type: TransactionType
    color_token: str | None
    icon: str
    is_essential: bool

    @computed_field  # type: ignore[prop-decorator]  # pydantic's documented pattern
    @property
    def takes_name(self) -> bool:
        """A transaction in it may have a name of its own, typed by the person."""
        return self.id in NAMED_CATEGORY_IDS
