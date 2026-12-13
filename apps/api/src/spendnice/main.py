"""API entry point: `fastapi run src/spendnice/main.py`."""

from spendnice.app_factory import create_app
from spendnice.core.config import get_settings

app = create_app(get_settings())
