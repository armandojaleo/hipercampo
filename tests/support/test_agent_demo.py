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


if __name__ == "__main__":
    run_tests(globals())
