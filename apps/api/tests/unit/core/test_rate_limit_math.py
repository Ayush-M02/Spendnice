from hypothesis import given
from hypothesis import strategies as st

from spendnice.core.rate_limit import Limit, seconds_until_allowed


@given(
    max_hits=st.integers(1, 50),
    window=st.integers(1, 3600),
    data=st.data(),
)
def test_waiting_as_told_is_enough_and_not_excessive(
    max_hits: int, window: int, data: st.DataObject
) -> None:
    limit = Limit("x", max_hits, window)
    hits = data.draw(st.integers(0, max_hits))
    previous = data.draw(st.integers(0, max_hits))
    elapsed = data.draw(st.integers(0, window - 1))

    def wait_after(seconds: int) -> int:
        windows, moment = divmod(elapsed + seconds, window)
        now_hits = hits if windows == 0 else 0
        before = {0: previous, 1: hits}.get(windows, 0)
        return seconds_until_allowed(limit, hits=now_hits, previous_hits=before, elapsed=moment)

    wait = wait_after(0)
    assert wait_after(wait) == 0
    if wait > 0:
        assert wait_after(wait - 1) > 0


def test_allows_exactly_the_limit_in_a_fresh_window() -> None:
    limit = Limit("x", 5, 900)
    assert seconds_until_allowed(limit, hits=4, previous_hits=0, elapsed=0) == 0
    assert seconds_until_allowed(limit, hits=5, previous_hits=0, elapsed=0) > 0
