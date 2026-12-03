"""Reflexes: a lesson that speaks up BEFORE the action that taught it.

Why (measured 2026-12-03, 104 real sessions, 11,767 actions): lesson #1599
("Bash heredocs corrupt backslashes here") existed, and the same day it was
walked into four times, because nothing connects a lesson to the moment it
applies. Recall could not find it from the command, nor from an English
description of it (the lesson is in Spanish).

The same replay said how a reflex must be built, or it is noise:
  - triggers written blind from a lesson's TEXT fired 317 times after their
    lessons existed and ~6 were pertinent (~2%): `git push` for a Forgejo-only
    lesson, `pip install -e` inside an edit of ci.yml, `badges.py` on a grep.
  - written from the verified MECHANISM, #1599 fired 8 times and ~6 were right,
    the three failed attempts of that day among them.
So a trigger is validated like a test: it must match the action that failed
(seen red) and must stay quiet on ordinary recent work.

Run:  python tests/cycle/test_reflexes.py
"""

import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/
from helpers import ROOT, run_tests  # noqa: E402

from hipercampo.cycle.memory import Hipercampo  # noqa: E402

HOOK = ROOT / "hipercampo" / "reflexhook.py"
BS = chr(92)

LESSON = ("in this Windows Bash a double backslash inside a heredoc arrives as a "
          "single one, and Python then turns it into a control character: write "
          "text with backslashes with the Edit tool")
TRIGGER = r"<<-?\s*'?\w+'?[\s\S]*\\\\"
BAD = "python - <<'EOF'\nwanted = re.findall(rf\"" + BS + BS + "b{var}\", body)\nEOF"
BENIGN = ["git status --short", "python -m pytest -q tests/cycle", "ls editor/media",
          "grep -n 'def learn' hipercampo/cycle/memory.py", "git log --oneline -5",
          "python tests/storage/test_exchange.py", "cd editor && npm test"]


def _transcripts(root: Path, commands, cwd="E:\\projects\\hipercampo", tool="Bash"):
    root.mkdir(parents=True, exist_ok=True)
    with open(root / "s.jsonl", "w", encoding="utf-8") as f:
        for i, c in enumerate(commands):
            f.write(json.dumps({"cwd": cwd, "timestamp": f"2026-12-01T10:{i % 60:02d}:00Z",
                                "message": {"content": [{"type": "tool_use", "id": f"t{i}",
                                                         "name": tool,
                                                         "input": {"command": c}}]}}) + "\n")


def _env(tmp_path, history):
    os.environ["HIPERCAMPO_TRANSCRIPTS"] = str(tmp_path / "transcripts")
    _transcripts(tmp_path / "transcripts", history)


def _hc(tmp_path):
    return Hipercampo(str(tmp_path / "m.db"), namespace="proj-x")


def _hook(tmp_path, command, tool="Bash", cwd="E:\\projects\\hipercampo", session="s1",
          enabled=True):
    env = dict(os.environ)
    env["HIPERCAMPO_DB"] = str(tmp_path / "m.db")
    if enabled:
        env["HIPERCAMPO_FORCE_ENABLED"] = "1"
    else:
        env.pop("HIPERCAMPO_FORCE_ENABLED", None)
    inp = {"command": command} if tool in ("Bash", "PowerShell") else {
        "file_path": "x.py", "content": command}
    payload = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": inp,
               "cwd": cwd, "session_id": session}
    r = subprocess.run([sys.executable, "-I", str(HOOK)], input=json.dumps(payload),
                       capture_output=True, text=True, env=env, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout or "{}")


def _ok_history():
    return BENIGN * 20                                   # 140 ordinary actions


def test_a_trigger_that_misses_its_own_failure_is_refused(tmp_path):
    _env(tmp_path, _ok_history())
    hc = _hc(tmp_path)
    try:
        r = hc.learn(LESSON, trigger=r"git\s+push", example=BAD)
        assert "error" in r and "example" in r["error"], r
        assert hc.reflexes() == []
        assert hc.identity()["n"] == 0, "the lesson was stored despite the refusal"
    finally:
        hc.close()


def test_a_trigger_that_fires_on_ordinary_work_is_refused(tmp_path):
    """The #683 failure: a lesson about pushing to Forgejo from git-bash, written
    as `git push`, matches every push to GitHub that worked."""
    _env(tmp_path, _ok_history() + ["git push origin main"] * 12)
    hc = _hc(tmp_path)
    try:
        r = hc.learn("git-bash uses its own empty ssh-agent when pushing to Forgejo",
                     trigger=r"\bgit\s+push\b", example="git push forgejo main")
        assert "error" in r and r.get("would_fire", 0) >= 12, r
        assert any("git push" in s for s in r.get("samples", [])), r
        assert hc.reflexes() == []
    finally:
        hc.close()


def test_a_valid_reflex_warns_before_the_action_without_deciding_permission(tmp_path):
    _env(tmp_path, _ok_history())
    hc = _hc(tmp_path)
    try:
        r = hc.learn(LESSON, trigger=TRIGGER, example=BAD)
        assert r.get("reflex", {}).get("id"), r
    finally:
        hc.close()
    out = _hook(tmp_path, BAD)
    spec = out.get("hookSpecificOutput", {})
    assert spec.get("hookEventName") == "PreToolUse", out
    assert "Edit tool" in spec.get("additionalContext", ""), out
    assert "permissionDecision" not in spec, "a reflex warns; it never grants or denies"


def test_ordinary_actions_and_other_tools_stay_silent(tmp_path):
    _env(tmp_path, _ok_history())
    hc = _hc(tmp_path)
    try:
        hc.learn(LESSON, trigger=TRIGGER, example=BAD)
    finally:
        hc.close()
    assert _hook(tmp_path, "git status --short") == {}
    assert _hook(tmp_path, BAD, tool="Write") == {}, "the reflex was learned for Bash only"


def test_where_limits_a_reflex_to_one_project(tmp_path):
    _env(tmp_path, _ok_history() + ["git push origin main"] * 12)
    hc = _hc(tmp_path)
    try:
        r = hc.learn("git-bash uses its own empty ssh-agent when pushing to Forgejo",
                     trigger=r"\bgit\s+push\b", example="git push forgejo main",
                     where="gestorcurricular")
        assert r.get("reflex", {}).get("id"), r       # the GitHub pushes were elsewhere
    finally:
        hc.close()
    assert _hook(tmp_path, "git push origin main") == {}
    assert _hook(tmp_path, "git push forgejo main",
                 cwd="D:\\projects\\gestorcurricular") != {}


def test_it_speaks_once_per_session_not_on_every_retry(tmp_path):
    _env(tmp_path, _ok_history())
    hc = _hc(tmp_path)
    try:
        hc.learn(LESSON, trigger=TRIGGER, example=BAD)
    finally:
        hc.close()
    assert _hook(tmp_path, BAD, session="s1") != {}
    assert _hook(tmp_path, BAD, session="s1") == {}, "repeated inside the cooldown"
    assert _hook(tmp_path, BAD, session="s2") != {}, "another session must hear it"
    db = sqlite3.connect(str(tmp_path / "m.db"))
    db.execute("UPDATE reflex_fires SET ts = ts - 7200")
    db.commit()
    db.close()
    assert _hook(tmp_path, BAD, session="s1") != {}, "after the cooldown it speaks again"
    hc = _hc(tmp_path)
    try:
        assert hc.reflexes()[0]["fires"] == 3, hc.reflexes()
    finally:
        hc.close()


def test_a_project_that_did_not_opt_in_hears_nothing(tmp_path):
    _env(tmp_path, _ok_history())
    hc = _hc(tmp_path)
    try:
        hc.learn(LESSON, trigger=TRIGGER, example=BAD)
    finally:
        hc.close()
    (tmp_path / "hipercampo.projects").write_text("D:\\somewhere\\else\n", encoding="utf-8")
    assert _hook(tmp_path, BAD, enabled=False) == {}


def test_unlearning_the_lesson_retires_its_reflex(tmp_path):
    _env(tmp_path, _ok_history())
    hc = _hc(tmp_path)
    try:
        r = hc.learn(LESSON, trigger=TRIGGER, example=BAD)
        hc.unlearn(r["id"])
        assert hc.reflexes() == []
    finally:
        hc.close()
    assert _hook(tmp_path, BAD) == {}


def test_with_little_history_it_is_kept_but_says_so(tmp_path):
    _env(tmp_path, BENIGN)                               # 7 actions: nothing to judge by
    hc = _hc(tmp_path)
    try:
        r = hc.learn(LESSON, trigger=TRIGGER, example=BAD)
        assert r["reflex"]["checked_against"] == 7, r
        assert "note" in r["reflex"], r
    finally:
        hc.close()


def test_broken_or_empty_triggers_are_refused(tmp_path):
    _env(tmp_path, _ok_history())
    hc = _hc(tmp_path)
    try:
        for bad in ("(", ".*", "a" * 400, ""):
            r = hc.learn(LESSON, trigger=bad, example=BAD) if bad else \
                hc.learn(LESSON, trigger=TRIGGER, example="")
            assert "error" in r, (bad, r)
        assert hc.reflexes() == []
    finally:
        hc.close()


def test_the_hook_does_not_load_the_engine(tmp_path):
    """It runs before EVERY command: importing the package pulls numpy and the
    whole cycle (~400 ms). It must stay on the standard library."""
    _env(tmp_path, _ok_history())
    env = dict(os.environ, HIPERCAMPO_DB=str(tmp_path / "m.db"), HIPERCAMPO_FORCE_ENABLED="1")
    payload = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash",
                          "tool_input": {"command": "ls"}, "cwd": str(tmp_path)})
    started = time.perf_counter()
    r = subprocess.run([sys.executable, "-I", "-X", "importtime", str(HOOK)], input=payload,
                       capture_output=True, text=True, env=env, timeout=30)
    assert r.returncode == 0, r.stderr
    assert "numpy" not in r.stderr and "hipercampo.cycle" not in r.stderr, \
        "the reflex hook imported the engine"
    assert time.perf_counter() - started < 5


def test_a_reflex_can_be_attached_to_a_lesson_already_learned(tmp_path):
    """The MCP path: hc_learn stays as it was (a parameter on an always-advertised
    tool cost +94 tokens on every request), and hc_reflex attaches the trigger."""
    _env(tmp_path, _ok_history())
    hc = _hc(tmp_path)
    try:
        lesson = hc.learn(LESSON)["id"]
        assert "error" in hc.add_reflex(lesson, r"git\s+push", BAD), "seen red is required"
        assert "error" in hc.add_reflex(lesson + 99, TRIGGER, BAD)
        r = hc.add_reflex(lesson, TRIGGER, BAD)
        assert r["reflex"]["id"] and "Edit tool" in r["lesson"], r
    finally:
        hc.close()
    assert "Edit tool" in _hook(tmp_path, BAD)["hookSpecificOutput"]["additionalContext"]


def test_the_cli_lists_how_often_each_spoke_and_retires_one(tmp_path):
    _env(tmp_path, _ok_history())
    hc = _hc(tmp_path)
    try:
        rid = hc.learn(LESSON, trigger=TRIGGER, example=BAD)["reflex"]["id"]
    finally:
        hc.close()
    _hook(tmp_path, BAD)
    env = dict(os.environ, HIPERCAMPO_DB=str(tmp_path / "m.db"), HIPERCAMPO_LOG="0")
    cli = [sys.executable, "-m", "hipercampo.cli", "reflexes"]
    listed = json.loads(subprocess.run(cli + ["--json"], capture_output=True, text=True,
                                       env=env, cwd=str(ROOT)).stdout)["reflexes"]
    assert [(r["id"], r["fires"]) for r in listed] == [(rid, 1)], listed
    assert subprocess.run(cli + ["--retire", str(rid)], capture_output=True, text=True,
                          env=env, cwd=str(ROOT)).returncode == 0
    assert _hook(tmp_path, BAD, session="s9") == {}, "a retired reflex still spoke"


def test_garbage_on_stdin_never_breaks_the_action(tmp_path):
    env = dict(os.environ, HIPERCAMPO_DB=str(tmp_path / "m.db"), HIPERCAMPO_FORCE_ENABLED="1")
    for stdin in ("", "not json", "[]", json.dumps({"hook_event_name": "PreToolUse"})):
        r = subprocess.run([sys.executable, "-I", str(HOOK)], input=stdin,
                           capture_output=True, text=True, env=env, timeout=30)
        assert r.returncode == 0 and json.loads(r.stdout) == {}, (stdin, r.stdout, r.stderr)


if __name__ == "__main__":
    raise SystemExit(run_tests(globals()))
