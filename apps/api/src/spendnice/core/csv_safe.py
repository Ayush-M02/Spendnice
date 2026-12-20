"""CSV output that spreadsheets will not execute as formulas (SECURITY.md §6)."""

import csv
import io
from collections.abc import Iterable, Iterator, Sequence
from decimal import Decimal

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def escape_cell(value: object) -> str:
    """Return the cell text, neutralised with a leading quote if it could be a formula.

    Numbers we produce are left alone, so a negative amount stays a number in a spreadsheet.
    """
    if isinstance(value, int | Decimal) and not isinstance(value, bool):
        return str(value)
    text = "" if value is None else str(value)
    return f"'{text}" if text.startswith(_FORMULA_PREFIXES) else text


def iter_csv(rows: Iterable[Sequence[object]]) -> Iterator[str]:
    """Yield one fully quoted CSV line per row, so large exports can be streamed."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, quoting=csv.QUOTE_ALL)
    for row in rows:
        writer.writerow([escape_cell(cell) for cell in row])
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate()
