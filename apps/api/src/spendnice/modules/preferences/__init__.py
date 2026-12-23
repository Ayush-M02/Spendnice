"""App preferences."""

from spendnice.modules.preferences.models import Theme
from spendnice.modules.preferences.router import router
from spendnice.modules.preferences.schemas import PreferencesDetails
from spendnice.modules.preferences.service import (
    create_default_preferences,
    get_preferences,
    read_preferences,
)

__all__ = [
    "PreferencesDetails",
    "Theme",
    "create_default_preferences",
    "get_preferences",
    "read_preferences",
    "router",
]
