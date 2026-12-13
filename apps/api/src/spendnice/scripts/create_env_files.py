"""Create missing local `.env` files from the examples, with fresh keys.

Never overwrites a file and never prints a value.
"""

import json
import os
import secrets
import sys
from base64 import b64encode
from pathlib import Path

from spendnice.core.crypto import KEY_BYTES

REPO_ROOT = Path(__file__).resolve().parents[5]
TARGETS = {
    "apps/api/.env.example": "apps/api/.env",
    "apps/web/.env.example": "apps/web/.env.local",
}


def fill_placeholders(template: str) -> str:
    """Replace the example keys with random ones."""
    generated = {
        "APP_ENCRYPTION_KEYS": json.dumps({"k1": b64encode(os.urandom(KEY_BYTES)).decode()}),
        "AUDIT_HASH_KEY": secrets.token_urlsafe(48),
    }
    lines = []
    for line in template.splitlines():
        name = line.partition("=")[0]
        lines.append(f"{name}={generated[name]}" if name in generated else line)
    return "\n".join(lines) + "\n"


def create_missing(root: Path) -> dict[str, bool]:
    """Create each missing file. Returns the path of each target and whether it was created."""
    results = {}
    for example, target in TARGETS.items():
        path = root / target
        is_missing = not path.exists()
        if is_missing:
            template = (root / example).read_text(encoding="utf-8")
            path.write_text(fill_placeholders(template), encoding="utf-8", newline="\n")
        results[target] = is_missing
    return results


def main() -> None:
    """Create the files and say what happened to each."""
    for target, created in create_missing(REPO_ROOT).items():
        sys.stdout.write(f"{target}: {'created' if created else 'already exists, left alone'}\n")


if __name__ == "__main__":
    main()
