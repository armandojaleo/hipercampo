"""The reflex hook: before each tool call, does this action match a lesson?

Claude Code runs it as a PreToolUse hook (`hipercampo hook-install` writes it):

    python -I <site-packages>/hipercampo/reflexhook.py

It runs before EVERY matching action, so it must be cheap: it never imports
the `hipercampo` package (numpy and the whole cycle, ~400 ms). It loads the two
standard-library modules it needs, support/config.py (where the memory is,
whether this project opted in, whether it is paused) and support/reflexcore.py
(what a reflex is), by file path, and reads the reflexes table with sqlite3.

What it may do, and nothing else:
  - say the lesson to the model (`additionalContext`). It NEVER sets a
    permission decision: a reflex warns, it does not allow or deny.
  - once per reflex per session, and again after 30 minutes: the same warning
    on every retry is how a warning turns into wallpaper.
  - record that it spoke (reflex id, session, time, a HASH of the action),
    unless the project is paused. Never the action itself: commands carry secrets.
Anything unexpected prints {} and exits 0: a reflex is never worth breaking the
action it was meant to help.
"""

import hashlib
import importlib.util
import json
import os
import sqlite3
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, os.path.join(_HERE, rel))
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {rel}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def decide(payload: dict) -> dict:
    if not isinstance(payload, dict) or payload.get("hook_event_name") != "PreToolUse":
        return {}
    tool = payload.get("tool_name")
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else os.getcwd()
    core = _load("_hc_reflexcore", os.path.join("support", "reflexcore.py"))
    if tool not in core.TOOLS:
        return {}
    text = core.action_text(tool, payload.get("tool_input"))
    if not text:
        return {}
    config = _load("_hc_config", os.path.join("support", "config.py"))
    if not config.project_enabled(cwd):
        return {}
    path = config.db_path()
    if not os.path.exists(path):
        return {}
    db = sqlite3.connect(f"file:{path}?mode=rw", uri=True, timeout=2.0)
    db.row_factory = sqlite3.Row
    try:
        try:
            rows = db.execute("SELECT * FROM reflexes WHERE active = 1 ORDER BY id").fetchall()
        except sqlite3.Error:
            return {}                         # a memory from before schema 10
        session = str(payload.get("session_id") or "")
        now = time.time()
        said = []
        for r in rows:
            if not core.applies(r["tools"], r["where_path"], tool, cwd):
                continue
            try:
                if not core.compile_trigger(r["pattern"]).search(text):
                    continue
            except ValueError:
                continue
            last = db.execute("SELECT MAX(ts) FROM reflex_fires WHERE reflex_id = ? "
                              "AND session_id = ?", (r["id"], session)).fetchone()[0]
            if last is not None and now - last < core.COOLDOWN_S:
                continue
            said.append(r)
            if not config.paused(cwd):
                try:
                    db.execute("INSERT INTO reflex_fires(reflex_id, session_id, ts, "
                               "action_hash) VALUES (?,?,?,?)",
                               (r["id"], session, now,
                                hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:16]))
                    db.commit()
                except sqlite3.Error:
                    pass                      # a busy database costs the record, not the warning
        if not said:
            return {}
        lines = ["[memory - reflex] this action matches a lesson learned before. "
                 "Check it before going on:"]
        lines += [f"  - (reflex #{r['id']}) {r['lesson'][:500]}" for r in said]
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                       "additionalContext": "\n".join(lines)}}
    finally:
        db.close()


def main() -> int:
    try:
        raw = sys.stdin.buffer.read().decode("utf-8", "replace")
        out = decide(json.loads(raw))
    except Exception:
        out = {}
    sys.stdout.write(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
