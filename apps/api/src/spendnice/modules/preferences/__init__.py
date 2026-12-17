"""App preferences."""

from spendnice.modules.preferences.models import Theme
from spendnice.modules.preferences.router import router
from spendnice.modules.preferences.service import create_default_preferences, get_preferences

__all__ = ["Theme", "create_default_preferences", "get_preferences", "router"]
