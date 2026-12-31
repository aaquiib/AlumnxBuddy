import pytest

from app import usage
from app.kb.search import fuse


def test_section_found_by_both_searches_ranks_first():
    assert fuse([[1, 2, 3], [4, 2, 5]], limit=2)[0] == 2


def test_repeated_chunks_do_not_boost_a_section():
    assert fuse([[1, 1, 1, 2]], limit=5) == [1, 2]


def test_cost_uses_input_and_output_prices():
    call = usage.Call("agent", "gemini-3.5-flash-lite", 1_000_000, 100_000, 10)
    assert call.cost_usd == pytest.approx(0.55)


def test_calls_are_collected_per_request():
    calls = usage.start()
    usage.record(usage.Call("tagging", "gemini-3.5-flash-lite", 1, 1, 1))
    assert [c.stage for c in calls] == ["tagging"]
