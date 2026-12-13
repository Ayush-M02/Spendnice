"""API entry point: `uvicorn spendnice.main:app`."""

from spendnice.app_factory import create_app
from spendnice.core.config import get_settings

app = create_app(get_settings())
