"""The form of a description used for search and, from M5, duplicate checks (DATA_MODEL.md §2)."""

import re
import unicodedata

from spendnice.core.limits import MAX_DESCRIPTION_CHARS

# 6 or more digits in a row: UTR, UPI, card or cheque numbers. They differ on every statement
# line, so they would hide a match.
_REFERENCE = re.compile(r"[0-9]{6,}")
# Banks join the parts of a description with these: "UPI/ZOMATO/412345678901/lunch".
_SEPARATORS = re.compile(r"[/|]+")


def normalise_description(text: str) -> str:
    """Return `text` in one case, without reference numbers, with single spaces."""
    text = unicodedata.normalize("NFKC", text).casefold()
    text = _SEPARATORS.sub(" ", _REFERENCE.sub(" ", text))
    return " ".join(text.split())[:MAX_DESCRIPTION_CHARS]
