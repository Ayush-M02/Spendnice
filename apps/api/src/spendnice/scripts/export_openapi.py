"""Write the OpenAPI contract. Needs no environment, so CI can run it without secrets."""

import json
import sys
from pathlib import Path

from fastapi import FastAPI

from spendnice.api import API_TITLE, API_VERSION, api_router


def openapi_json() -> str:
    """Return the contract as stable, diff-friendly JSON."""
    app = FastAPI(title=API_TITLE, version=API_VERSION)
    app.include_router(api_router)
    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str]) -> None:
    """Write to the path given, or to stdout."""
    if argv:
        Path(argv[0]).write_text(openapi_json(), encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(openapi_json())


if __name__ == "__main__":
    main(sys.argv[1:])
