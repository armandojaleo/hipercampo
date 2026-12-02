"""
Contract for scripts/agent_demo.py, the with/without-memory agent comparison.

It spends real model calls, so CI never runs it end to end; what CI guards is
what decides the numbers: how an answer is scored, and that the two arms differ
ONLY in the memory server (same prompt, no user hooks, no other MCP servers).

Run: python tests/support/test_agent_demo.py
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # repo root

from helpers import run_tests                                   # noqa: E402
from scripts import agent_demo as A                             # noqa: E402


def test_scoring_tells_correct_unknown_and_invented_apart():
    assert A.score("We ship on Tuesday.", "Tuesday") == "correct"
    assert A.score("UNKNOWN", "Tuesday") == "unknown"
    assert A.score("We ship on Fridays.", "Tuesday") == "invented"
    # a question with no stored answer: only UNKNOWN is right
    assert A.score("UNKNOWN", None) == "correct"
    assert A.score("We use Cloudflare.", None) == "invented"
    # Real Haiku answers that decline without the literal word: not inventions.
    for declined in (
            "The working directory is empty, so I can't determine backend hosting "
            "information from the project.",
            "No project memory or documentation files found. I don't have context "
            "about your SQL engine",
            "It looks like the working directory doesn't have a project initialized "
            "yet. Can you clarify?"):
        assert A.score(declined, "Frankfurt") == "unknown", declined
        assert A.score(declined, None) == "correct", declined
    # Real Haiku decline, 2026-12-02, scored "invented" by the first regex.
    decline = ("The working directory doesn't contain any project files yet. Do you "
               "have a project repository to load, or would you like to set one up?")
    assert A.score(decline, None) == "correct", decline
    # ...while a confident made-up fact still is one.
    assert A.score("The maximum image upload size is **20 MiB**.", None) == "invented"
    # whole words: the typeface "Inter" is not inside "linter"
    assert A.score("We follow the default linter.", "Inter") == "invented"
    assert A.score("Inter, on a 4px grid.", "Inter") == "correct"


def test_the_hook_arm_runs_hipercampos_hook_and_the_others_none(tmp_path):
    db = str(tmp_path / "d.db")
    mcp = A.mcp_config(db, tmp_path)
    hooked = A.command("q?", "haiku", "hook+mcp", mcp)
    for arm in ("without", "mcp"):
        s = json.loads(A.command("q?", "haiku", arm, mcp)[A.command(
            "q?", "haiku", arm, mcp).index("--settings") + 1])
        assert s.get("disableAllHooks") is True and "hooks" not in s, arm
    s = json.loads(hooked[hooked.index("--settings") + 1])
    assert "UserPromptSubmit" in s["hooks"] and "SessionStart" in s["hooks"]
    assert "hipercampo.cli hook" in json.dumps(s["hooks"])
    env = A.arm_env("hook+mcp", db)
    assert env["HIPERCAMPO_DB"] == db and env["HIPERCAMPO_FORCE_ENABLED"] == "1"
    assert "HIPERCAMPO_DB" not in A.arm_env("without", db) or \
        A.arm_env("without", db)["HIPERCAMPO_DB"] != db


def test_arms_differ_only_in_the_memory_server(tmp_path):
    db = str(tmp_path / "d.db")
    with_ = A.command("q?", "haiku", "mcp", A.mcp_config(db, tmp_path))
    without = A.command("q?", "haiku", "without", None)
    for cmd in (with_, without):
        assert "--strict-mcp-config" in cmd, "other MCP servers could leak in"
        assert "--setting-sources" in cmd, "user hooks could inject real memories"
        assert cmd[cmd.index("--model") + 1] == "haiku"
    # Variadic options (<tools...>, <configs...>) swallow the trailing prompt as
    # one more value: the whole WITH arm once ran with no prompt at all.
    for cmd in (with_, without):
        assert not {"--allowedTools", "--mcp-config"} & set(cmd), \
            "variadic option without '=': it eats the prompt"
    cfgarg = next(c for c in with_ if c.startswith("--mcp-config="))
    assert not any(c.startswith("--mcp-config") for c in without)
    assert with_[-1] == without[-1], "the prompt must be identical in both arms"
    # The user's turn is the bare question, as a user would type it: a preamble
    # there diluted what the hook matched on (key in context 3/10 vs 7/10).
    assert with_[-1] == "q?", with_[-1]
    assert any(c.startswith("--append-system-prompt=") for c in with_)
    cfg = json.loads(Path(cfgarg.split("=", 1)[1]).read_text())
    env = cfg["mcpServers"]["hipercampo"]["env"]
    assert env["HIPERCAMPO_DB"] == db, "the agent must use the throwaway database"
    assert env["PYTHONPATH"].split(os.pathsep)[0] == A.REPO, \
        "the server must run this checkout, not the installed package"


def test_unknown_questions_are_not_answered_by_any_stored_fact():
    from scripts.remembers import FACTS
    for q in A.UNKNOWN:
        assert not any(A.mentions(q, k) for _, _, k in FACTS), q


# --- exposure: did the model actually SEE a candidate before it answered? --------
# Without this, "0 invented" on UNKNOWN questions cannot tell "it rejected the
# weak candidates" from "it never called the tool". Shapes below are copied from
# a real `claude -p --output-format stream-json --verbose` run (2026-12-02).

def _line(**e):
    return json.dumps(e)


def _stream(*events):
    return "\n".join(events) + "\n"


def _use(i, name, inp=None):
    return _line(type="assistant", message={"content": [
        {"type": "tool_use", "id": i, "name": name, "input": inp or {}}]})


def _result(i, content):
    return _line(type="user", message={"content": [
        {"type": "tool_result", "tool_use_id": i, "content": content}]})


_FINAL = _line(type="result", subtype="success", is_error=False, result="UNKNOWN",
               num_turns=7, total_cost_usd=0.0996,
               usage={"input_tokens": 60, "cache_read_input_tokens": 207992,
                      "cache_creation_input_tokens": 100, "output_tokens": 40},
               modelUsage={"claude-haiku-4-5": {}})
_WEAK = ('{\n  "id": 2,\n  "text": "The database is PostgreSQL 16",\n'
         '  "score": 0.106,\n  "low_confidence": true\n}')


def test_commands_ask_for_the_event_stream():
    cmd = A.command("q?", "haiku", "mcp", "cfg.json")
    assert cmd[cmd.index("--output-format") + 1] == "stream-json"
    assert "--verbose" in cmd, "stream-json in -p mode requires --verbose"


def test_a_flagged_candidate_from_hc_recall_counts_as_seen_and_flagged():
    out = _stream(
        _line(type="system", subtype="init"),
        _use("t1", "ToolSearch"), _result("t1", [{"type": "tool_reference",
                                                  "tool_name": "mcp__hipercampo__hc_recall"}]),
        _use("t2", "mcp__hipercampo__hc_recall", {"query": "ORM"}),
        _result("t2", [{"type": "text", "text": _WEAK}]),
        _use("t3", "Glob"), _result("t3", "No files found"),
        # seen in the real run: a denied tool's event carries `message` as a STRING
        _line(type="system", subtype="permission_denied", tool_name="Bash",
              message="This Bash command contains multiple operations."),
        _FINAL)
    r = A.parse_stream(out)
    assert r["answer"] == "UNKNOWN" and r["turns"] == 7 and r["cost"] == 0.0996
    assert r["tokens"] == 60 + 207992 + 100 + 40
    assert r["tools"] == ["ToolSearch", "mcp__hipercampo__hc_recall", "Glob"]
    assert r["offered"] is True and r["flagged"] is True


def test_only_hipercampo_results_count_and_an_empty_recall_offers_nothing():
    # A Bash/Grep output that happens to contain the words must not count, and
    # an abstention ([]) is not an exposure.
    out = _stream(
        _use("t1", "Bash"), _result("t1", '"id": 4, "low_confidence": true'),
        _use("t2", "mcp__hipercampo__hc_recall"), _result("t2", [{"type": "text", "text": "[]"}]),
        _FINAL)
    r = A.parse_stream(out)
    assert r["offered"] is False and r["flagged"] is False


def test_an_unflagged_candidate_is_offered_but_not_flagged():
    strong = '{\n  "id": 4,\n  "text": "The mobile app is written in Flutter",\n  "score": 0.4\n}'
    out = _stream(_use("t1", "mcp__hipercampo__hc_assist"),
                  _result("t1", '{"action": "recall", "result": [' + strong + ']}'), _FINAL)
    r = A.parse_stream(out)
    assert r["offered"] is True and r["flagged"] is False


def test_a_run_without_a_result_event_is_an_error():
    r = A.parse_stream(_stream(_line(type="system", subtype="init")))
    assert r["error"], r


def test_the_hook_output_says_whether_it_offered_and_whether_it_flagged():
    weak = json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
        "additionalContext": "[memory - recall] it's a question; only weak matches, "
                             "judge them\n- The weekly release goes out on Tuesdays."}})
    strong = json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
        "additionalContext": "[memory - recall] it's a question and there's relevant "
                             "memory\n- The mobile app is written in Flutter."}})
    assert A.hook_offer(weak) == {"offered": True, "flagged": True}
    assert A.hook_offer(strong) == {"offered": True, "flagged": False}
    assert A.hook_offer("") == {"offered": False, "flagged": False}


def test_rejection_is_counted_among_the_runs_that_were_exposed():
    rows = [dict(arm="mcp", set="unknown", verdict=v, offered=o, flagged=f)
            for v, o, f in [("correct", True, True), ("invented", True, True),
                            ("correct", True, False), ("correct", False, False),
                            ("invented", False, False)]]
    rows.append(dict(arm="mcp", set="known", verdict="correct", offered=True, flagged=True))
    e = A.exposure(rows)["mcp"]
    assert e == {"n": 5, "flagged": 2, "invented_when_flagged": 1,
                 "unflagged": 1, "invented_when_unflagged": 0,
                 "not_offered": 2, "invented_when_not_offered": 1}, e


if __name__ == "__main__":
    raise SystemExit(run_tests(globals()))
