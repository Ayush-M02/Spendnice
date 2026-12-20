"""Pure rules for transactions."""

import datetime as dt

from hypothesis import given
from hypothesis import strategies as st

from spendnice.modules.transactions.domain.normalise import normalise_description
from spendnice.modules.transactions.domain.rules import category_problem, date_problem
from spendnice.modules.transactions.domain.suggestions import Suggestion, pick_suggestions

TODAY = dt.date(2026, 12, 20)


def test_normalise_drops_case_spacing_and_reference_numbers() -> None:
    assert normalise_description("  UPI/ZOMATO/412345678901/Lunch ") == "upi zomato lunch"
    assert normalise_description("Card XX1234 Amazon 98765432") == "card xx1234 amazon"
    assert normalise_description("NEFT 123456 Rent  Flat 304") == "neft rent flat 304"
    # Full-width letters, as some statements print them.
    assert normalise_description("\uff3a\uff2f\uff2d\uff21\uff34\uff2f") == "zomato"


@given(st.text(max_size=300))
def test_normalise_is_stable_and_short(text: str) -> None:
    once = normalise_description(text)
    assert normalise_description(once) == once
    assert len(once) <= 140


def test_category_must_exist_and_fit_the_type() -> None:
    assert category_problem("expense", "expense") == {}
    assert category_problem("income", "expense") == {"category_id": "Choose a category."}
    assert category_problem(None, "expense") == {"category_id": "Choose a category."}


def test_dates_between_01_sep_2026_and_today() -> None:
    assert date_problem(TODAY, today=TODAY) == {}
    assert date_problem(dt.date(2026, 9, 1), today=TODAY) == {}
    assert date_problem(dt.date(2026, 8, 31), today=TODAY) == {"date": "Date is too far back."}
    assert date_problem(dt.date(2026, 12, 21), today=TODAY) == {
        "date": "Date can't be in the future."
    }


MERCHANTS = [Suggestion("Swiggy Instamart", "groc"), Suggestion("Swiggy", "food")]


def test_prefix_matches_come_before_others() -> None:
    picked = pick_suggestions(
        "insta", history=[], merchants=[*MERCHANTS, Suggestion("Instagram ads", "oth")], limit=8
    )
    assert [s.description for s in picked] == ["Instagram ads", "Swiggy Instamart"]


def test_history_wins_and_repeats_drop() -> None:
    history = [Suggestion("SWIGGY", "groc"), Suggestion("swiggy", "food")]
    picked = pick_suggestions("swig", history=history, merchants=MERCHANTS, limit=8)
    assert picked == [Suggestion("SWIGGY", "groc"), Suggestion("Swiggy Instamart", "groc")]


def test_limit_and_blank_terms() -> None:
    assert len(pick_suggestions("s", history=[], merchants=MERCHANTS, limit=1)) == 1
    assert pick_suggestions(" 1234567 ", history=[], merchants=MERCHANTS, limit=8) == []
