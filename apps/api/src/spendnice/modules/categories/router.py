"""The category list, for forms, colours and icons."""

from fastapi import APIRouter

from spendnice.modules.auth import ReadLimit, SignedIn
from spendnice.modules.categories.registry import CATEGORIES
from spendnice.modules.categories.schemas import CategoryDetails

router = APIRouter(prefix="/categories", tags=["categories"], dependencies=[SignedIn])


@router.get("", operation_id="categories_list", dependencies=[ReadLimit])
async def list_categories() -> list[CategoryDetails]:
    """Return every category in display order: expenses, then income, then transfers."""
    return [CategoryDetails.model_validate(category) for category in CATEGORIES]
