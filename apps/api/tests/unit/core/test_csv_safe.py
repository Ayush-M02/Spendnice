import csv
import io

import pytest

from spendnice.core.csv_safe import escape_cell, iter_csv


@pytest.mark.parametrize("text", ["=1+1", "+91", "-450", "@SUM(A1)", "\tx", "\rx"])
def test_neutralises_formulas(text: str) -> None:
    assert escape_cell(text) == f"'{text}"


def test_leaves_ordinary_values_alone() -> None:
    assert escape_cell("Café = good") == "Café = good"
    assert escape_cell(None) == ""
    assert escape_cell(45000) == "45000"


def test_quotes_everything_and_survives_a_round_trip() -> None:
    rows: list[list[object]] = [["a,b", 'say "hi"'], ["line\nbreak", None]]
    text = "".join(iter_csv(rows))
    assert text.startswith('"a,b","say ""hi"""')
    assert list(csv.reader(io.StringIO(text, newline=""))) == [
        ["a,b", 'say "hi"'],
        ["line\nbreak", ""],
    ]
