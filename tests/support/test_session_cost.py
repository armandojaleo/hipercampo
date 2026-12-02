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
from scripts.session_cost import compaction_report, replay_with_cuts  # noqa: E402


def _call(mid, ctx, *tools):
    """One assistant row as Claude Code writes it: usage + tool_use blocks."""
    return {"type": "assistant", "message": {
        "id": mid, "usage": {"input_tokens": 0, "cache_read_input_tokens": ctx},
        "content": [{"type": "tool_use", "name": n, "input": i} for n, i in tools]}}


SUMMARY = {"type": "user", "isCompactSummary": True, "message": {"content": "..."}}


def _read(path):
    return ("Read", {"file_path": path})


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


# --- what each compaction cost and saved --------------------------------------

def test_a_session_without_compaction_reports_none():
    assert compaction_report([_call("a", 10), _call("b", 20)]) == []


def test_compaction_reports_where_and_the_context_drop():
    rows = [_call("a", 100), _call("b", 400), SUMMARY, _call("c", 60), _call("d", 70)]
    [c] = compaction_report(rows)
    assert (c["at_call"], c["before"], c["after"]) == (2, 400, 60), c


def test_one_message_on_several_rows_is_one_call():
    rows = [_call("a", 100), _call("a", 100), _call("b", 400), SUMMARY, _call("c", 60)]
    assert compaction_report(rows)[0]["at_call"] == 2


def test_rereads_count_files_already_read_before_the_compaction():
    rows = [_call("a", 100, _read("E:\\p\\src\\old.py")), SUMMARY,
            _call("b", 60, _read("E:\\p\\src\\old.py")),       # lost, read again
            _call("c", 70, _read("E:\\p\\src\\new.py"))]       # first time: not a re-read
    [c] = compaction_report(rows)
    assert (c["reads_after"], c["rereads"]) == (2, 1), c
    assert c["reread_files"] == ["old.py"]


def test_shell_reads_count_like_the_read_tool():
    rows = [_call("a", 100, ("Bash", {"command": "sed -n 1,80p scripts/x.py"})), SUMMARY,
            _call("b", 60, ("Bash", {"command": "cat /e/p/scripts/x.py | head"}))]
    assert compaction_report(rows)[0]["rereads"] == 1


def test_a_file_edited_after_compaction_and_then_read_is_not_a_loss():
    # Reading back what you just changed is checking, not recovering context.
    rows = [_call("a", 100, _read("x.py")), SUMMARY,
            _call("b", 60, ("Edit", {"file_path": "x.py"})),
            _call("c", 70, _read("x.py"))]
    assert compaction_report(rows)[0]["rereads"] == 0


def test_a_file_first_read_after_compaction_is_never_a_reread():
    # Only what was known BEFORE the summary can have been lost by it.
    rows = [_call("a", 100), SUMMARY,
            _call("b", 60, _read("new.py")), _call("c", 70, _read("new.py"))]
    assert compaction_report(rows)[0]["rereads"] == 0


def test_only_the_window_after_the_compaction_counts():
    rows = [_call("a", 100, _read("x.py")), SUMMARY, _call("b", 60), _call("c", 70),
            _call("d", 80, _read("x.py"))]
    assert compaction_report(rows, window=2)[0]["rereads"] == 0
    assert compaction_report(rows, window=3)[0]["rereads"] == 1


def test_the_last_call_in_the_window_counts_on_all_its_rows():
    # Claude Code writes one row per content block, all with the same id: a
    # read on the second row of the window's last call is still inside it.
    rows = [_call("a", 100, _read("x.py")), SUMMARY,
            _call("b", 60), _call("b", 60, _read("x.py"))]
    assert compaction_report(rows, window=1)[0]["rereads"] == 1


def test_two_compactions_each_get_their_own_report():
    rows = [_call("a", 100, _read("x.py")), SUMMARY,
            _call("b", 300, _read("x.py")), SUMMARY,
            _call("c", 50, _read("x.py"))]
    r = compaction_report(rows)
    assert [(c["before"], c["after"], c["rereads"]) for c in r] == \
        [(100, 300, 1), (300, 50, 1)], r


if __name__ == "__main__":
    raise SystemExit(run_tests(globals()))
