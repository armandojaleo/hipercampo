"""
How many tokens does hipercampo cost? Measure it; do not guess.

A memory that occupies half the context window does not help; it gets in the way.
This script measures the TWO very different sources of cost:

  1. MCP tool descriptions, sent with EVERY request in the session. This fixed,
     permanent cost occupies context even when memory is never used. It is often
     the largest and least visible cost.
  2. Hook injection, paid only on turns that trigger it.

Usage:
    python scripts/tokens.py              # measure against a seeded throwaway DB
    python scripts/tokens.py --json       # machine-readable before/after output
"""

import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hipercampo.support.budget import is_estimate, estimate_tokens, method  # noqa: E402

# The bill runs against a throwaway database seeded with KNOWN facts, never the
# user's real one: otherwise the numbers depend on whatever that database holds and
# nobody else can reproduce them. Distractors make recall earn its hits.
SEED = [
    "Lists are shared through a URL like /share?l=<ids>, because user accounts were "
    "out of scope for the first release.",
    "We chose VSA hypervectors instead of embeddings: they run CPU-only, need no "
    "model download, and bind roles (subject, predicate, object) algebraically.",
    "The release checklist: bump the version, update the CHANGELOG, tag, then "
    "publish to PyPI from CI.",
    "The viewer is a VS Code webview that reads JSON emitted by the Python CLI.",
    "Backups are written atomically to a temp file and renamed into place.",
]

# Prompts representative of a real session: some should trigger memory and others
# should NOT. Non-triggers matter just as much: memory speaking when nobody asked
# is pure waste.
PROMPTS = [
    ("question with context", "how are lists shared in the project?", True),
    ("generic question", "what should I do now?", False),
    ("trivial statement", "tomorrow I will buy bread", False),
    ("short technical order", "fix the button bug", False),
    ("greeting", "hi there", False),
    ("architecture question", "why VSA hypervectors instead of embeddings?", True),
]


def _seed(path: str) -> None:
    """Create the throwaway database with the known facts."""
    os.environ["HIPERCAMPO_LOG"] = "0"   # the seeding is not part of the bill
    from hipercampo import Hipercampo
    hc = Hipercampo(path)
    try:
        for fact in SEED:
            hc.remember(fact, importance=0.7)
    finally:
        hc.close()


def _hook(prompt: str, env: dict) -> str:
    """Run the hook as Claude Code does and return the injected context."""
    r = subprocess.run([sys.executable, "-m", "hipercampo.cli", "hook"],
                       input=json.dumps({"prompt": prompt}), capture_output=True,
                       text=True, encoding="utf-8", env=env)
    try:
        d = json.loads(r.stdout or "{}")
    except json.JSONDecodeError:
        return ""
    return d.get("hookSpecificOutput", {}).get("additionalContext", "")


def _tools(env: dict) -> tuple[int, int]:
    """Perform a raw MCP handshake and return (tool count, definition tokens)."""
    msgs = "\n".join([
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                    "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                               "clientInfo": {"name": "t", "version": "0"}}}),
        json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
        json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})])
    r = subprocess.run([sys.executable, "-m", "hipercampo.server"], input=msgs,
                       capture_output=True, text=True, encoding="utf-8", env=env)
    for line in r.stdout.splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if d.get("id") == 2:
            tools = d.get("result", {}).get("tools", [])
            return len(tools), estimate_tokens(json.dumps(tools, ensure_ascii=False))
    return 0, 0


def measure(db: str) -> dict:
    """Measure tool definitions and hook injections against the database at `db`."""
    env = dict(os.environ, HIPERCAMPO_LOG="0", HIPERCAMPO_DB=db,
               HIPERCAMPO_NAMESPACE="default")
    n_tools, t_tools = _tools(env)

    rows, triggers, false_triggers = [], 0, 0
    for label, prompt, should_trigger in PROMPTS:
        ctx = _hook(prompt, env)
        tk = estimate_tokens(ctx)
        if tk:
            triggers += 1
            if not should_trigger:
                false_triggers += 1
        rows.append({"case": label, "tokens": tk, "expected": should_trigger,
                     "waste": bool(tk and not should_trigger)})

    per_turn = sum(row["tokens"] for row in rows) / len(rows)
    return {
        "estimated": is_estimate(), "method": method(), "seeded_facts": len(SEED),
        "tools": {"count": n_tools, "tokens_per_request": t_tools},
        "hook": {"average_per_turn": round(per_turn),
                 "triggered_turns": f"{triggers}/{len(rows)}",
                 "false_triggers": false_triggers, "detail": rows},
        # Typical 30-turn session. Tool definitions are paid on every request;
        # hook context is paid only on turns that trigger it. This is hipercampo's
        # OWN overhead, not a saving on the session.
        "thirty_turn_session": {"tools": t_tools * 30,
                                "hook": round(per_turn * 30),
                                "total": round(t_tools * 30 + per_turn * 30)},
    }


def render(report: dict, out=None) -> None:
    """Print the bill. ASCII only: a Windows console (cp1252) must not crash it."""
    out = out or sys.stdout
    p = lambda text="": print(text, file=out)  # noqa: E731
    p()
    p(f"HIPERCAMPO TOKEN COST (ESTIMATED: {report['method']})")
    p("=" * 60)
    t = report["tools"]
    p()
    p(f"1. MCP tools: {t['count']} - {t['tokens_per_request']} tokens ON EVERY REQUEST")
    p("   (fixed cost: occupies context even when memory is unused)")
    p()
    p("2. Hook, per turn:")
    for row in report["hook"]["detail"]:
        if row["waste"]:
            marker = "  <- WASTE"
        elif row["expected"] and not row["tokens"]:
            marker = "  <- MISSED (should have recalled)"
        else:
            marker = "" if row["tokens"] else "  (correctly silent)"
        p(f"   {row['case']:24} {row['tokens']:5} tok{marker}")
    h = report["hook"]
    p()
    p(f"   average per turn: {h['average_per_turn']} tok - triggers on "
      f"{h['triggered_turns']} - false triggers: {h['false_triggers']}")
    s = report["thirty_turn_session"]
    p()
    p(f"3. 30-turn session overhead: {s['tools']} (tools) + {s['hook']}"
      f" (hook) = {s['total']} tokens")
    p()


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="hc_tokens_") as tmp:
        db = os.path.join(tmp, "bill.db")
        _seed(db)
        report = measure(db)
    if "--json" in sys.argv:
        print(json.dumps(report, ensure_ascii=True, indent=2))
    else:
        render(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
