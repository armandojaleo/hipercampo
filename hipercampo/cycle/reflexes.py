"""Reflexes: a learned lesson that speaks up BEFORE the action that taught it.

A lesson in memory waits to be asked. Measured 2026-12-03 over 104 real
sessions: lesson #1599 (heredocs corrupt backslashes here) was walked into four
times the day after it was written, and recall could not find it from the
command about to run. A reflex ties the lesson to the ACTION: a trigger (a
regular expression over the command, or over the text a Write/Edit puts down),
checked by a hook before each tool call (reflexhook.py).

The same replay decided the rules, because a trigger written loosely is noise:
written blind from lessons' text, triggers fired 317 times after their lessons
existed and ~6 were pertinent. So a trigger is accepted like a test:

  - it must match the action that FAILED (`example`): seen red, or it is
    decoration;
  - it must stay quiet on ordinary recent work: replayed over the latest saved
    sessions of this machine, it may fire on at most MAX_RATE of them. 3% sits
    between what the replay showed useful (the heredoc trigger, 2.3% of Bash
    actions) and what it showed noisy (`git push`, 4.0%; any heredoc with a
    backslash, 13.5%). Thin margins on both sides: the real test is use.
  - `where` (a fragment of the project path) is what a lesson about one
    repository needs, and what the Forgejo lesson lacked.

It warns; it never grants or denies a permission. Reflexes live with the
working identity (`__self__`), like the lessons they belong to.
"""

import os
import time

from ..support import reflexcore

MAX_RATE = float(os.environ.get("HIPERCAMPO_REFLEX_MAX_RATE", "0.03"))
MIN_HISTORY = 100
HISTORY = 3000
_SAMPLES = 3


def check(trigger, example, tools=None, where=None) -> dict:
    """Validates a trigger before anything is stored: {"error": ...} or the
    fields to store plus how it was checked."""
    try:
        rx = reflexcore.compile_trigger(trigger)
        tool_list = reflexcore.parse_tools(tools)
    except ValueError as e:
        return {"error": str(e)}
    if not isinstance(example, str) or not example.strip():
        return {"error": "a trigger needs `example`: the action that failed, which "
                         "it must match"}
    if not rx.search(example):
        return {"error": "the trigger does not match its own example (the action that "
                         "failed): it would never have fired when it mattered"}
    where = (where or "").strip()
    history = [(t, text) for t, text, cwd in reflexcore.recent_actions(tool_list, HISTORY)
               if text.strip() != example.strip() and reflexcore.in_place(where, cwd)]
    hits = [text for _t, text in history if rx.search(text)]
    n = len(history)
    out = {"pattern": rx.pattern, "tools": ",".join(tool_list), "where": where,
           "checked_against": n, "would_fire": len(hits),
           "rate": round(len(hits) / n, 4) if n else None}
    if n >= MIN_HISTORY and len(hits) / n > MAX_RATE:
        return {"error": f"the trigger fires on {len(hits)} of the last {n} ordinary "
                         f"actions ({len(hits) / n:.1%}, limit {MAX_RATE:.0%}): it would "
                         "be noise. Narrow it to the mechanism, or limit it with `where`.",
                "would_fire": len(hits), "checked_against": n,
                "samples": [" ".join(h.split())[:120] for h in hits[:_SAMPLES]]}
    if n < MIN_HISTORY:
        out["note"] = (f"only {n} earlier actions to judge it by: kept, but its noise "
                       "is unmeasured")
    return out


def add(store, checked: dict, lesson: str, memory_id) -> dict:
    with store.transaction():
        cur = store.db.execute(
            "INSERT INTO reflexes(namespace, created, pattern, tools, where_path, lesson, "
            "memory_id, active, checked_against, rate) VALUES (?,?,?,?,?,?,?,1,?,?)",
            (store.namespace, time.time(), checked["pattern"], checked["tools"],
             checked["where"], lesson, memory_id, checked["checked_against"],
             checked["rate"]))
    out = {k: checked[k] for k in ("pattern", "tools", "where", "checked_against",
                                   "would_fire")}
    out["id"] = int(cur.lastrowid)
    if "note" in checked:
        out["note"] = checked["note"]
    return out


def listing(store, include_retired: bool = False) -> list[dict]:
    q = ("SELECT r.*, (SELECT COUNT(*) FROM reflex_fires f WHERE f.reflex_id = r.id) "
         "AS fires, (SELECT MAX(ts) FROM reflex_fires f WHERE f.reflex_id = r.id) "
         "AS last_fired FROM reflexes r WHERE r.namespace = ?")
    if not include_retired:
        q += " AND r.active = 1"
    return [dict(r) for r in store.db.execute(q + " ORDER BY r.id", (store.namespace,))]


def retire(store, reflex_id=None, memory_id=None) -> int:
    col, val = ("id", reflex_id) if reflex_id is not None else ("memory_id", memory_id)
    with store.transaction():
        cur = store.db.execute(
            f"UPDATE reflexes SET active = 0 WHERE {col} = ? AND namespace = ? "
            "AND active = 1", (val, store.namespace))
    return cur.rowcount
