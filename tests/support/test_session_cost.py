"""
Contract for the cut-and-resume replay in scripts/session_cost.py.

The replay takes a REAL per-call context series and asks: had the session been
cut whenever it reached `threshold` and resumed from a bookmark, how much context
would the same work have read? Growth between calls is the real one; only the
history carried over is replaced by base + bookmark.

Run: python tests/support/test_session_cost.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # repo root

from helpers import run_tests                                   # noqa: E402
from scripts.session_cost import replay_with_cuts               # noqa: E402


def test_no_cut_below_threshold_is_the_real_session():
    r = replay_with_cuts([10, 20, 30], threshold=1000, bookmark=1)
    assert r["calls"] == [10, 20, 30] and r["cuts"] == 0


def test_cut_resets_history_to_base_plus_bookmark_keeping_real_growth():
    r = replay_with_cuts([10, 20, 30, 40, 50], threshold=30, bookmark=1)
    # call 3 reaches 30 -> cut; call 4 = base 10 + bookmark 1 + real growth 10
    assert r["calls"] == [10, 20, 30, 21, 31], r
    assert r["cuts"] == 1, "a cut is a resumed session; the last call resumes nothing"
    assert r["total"] == 112 and r["real_total"] == 150


def test_a_real_drop_never_goes_below_a_fresh_session():
    # Claude Code's own compaction drops the context; replayed as growth it
    # must not push the cut session under what a fresh one costs.
    r = replay_with_cuts([10, 40, 5, 15], threshold=30, bookmark=2)
    assert min(r["calls"]) >= 10, r


if __name__ == "__main__":
    run_tests(globals())
