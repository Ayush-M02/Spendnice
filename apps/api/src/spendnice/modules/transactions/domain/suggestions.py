"""Descriptions to offer while someone types one, each with the category it suggests."""

from collections.abc import Iterable
from dataclasses import dataclass

from spendnice.modules.transactions.domain.normalise import normalise_description


@dataclass(frozen=True, slots=True)
class Suggestion:
    description: str
    category_id: str


def pick_suggestions(
    term: str, *, history: Iterable[Suggestion], merchants: Iterable[Suggestion], limit: int
) -> list[Suggestion]:
    """Return up to `limit` suggestions matching `term`, without repeats.

    `history` is the person's own matching descriptions, newest first, so each one keeps the
    category they used last. Built-in merchants follow, those starting with the term first.
    """
    key = normalise_description(term)
    if not key:
        return []
    matching = [s for s in merchants if key in normalise_description(s.description)]
    matching.sort(key=lambda s: not normalise_description(s.description).startswith(key))
    picked: dict[str, Suggestion] = {}
    for suggestion in [*history, *matching]:
        picked.setdefault(normalise_description(suggestion.description), suggestion)
        if len(picked) == limit:
            break
    return list(picked.values())
