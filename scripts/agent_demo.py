"""
Does an agent WITH hipercampo do better than one without? Real model calls. Run:
    python scripts/agent_demo.py --model haiku
    python scripts/agent_demo.py --model sonnet --n 10 --json > results.json

Spends real tokens: 2 x N runs per arm (default N=10, 3 arms -> 60 runs).

Three arms, identical except for the memory pieces:
  without   claude -p with no MCP server and no hooks
  mcp       + hipercampo's MCP server on a throwaway database seeded with the 20
            project facts of scripts/remembers.py; the model must decide to call it
  hook+mcp  + the SessionStart/UserPromptSubmit hook, as `hipercampo hook-install`
            sets it up for Claude Code: memory is offered without being asked for
All run in an empty directory with user settings NOT loaded (no user hooks) and
with --strict-mcp-config (no other MCP server), on the same prompt, which never
mentions memory.

Two question sets:
  KNOWN    paraphrased questions whose answer IS in the memory
  UNKNOWN  project questions whose answer is NOT: the right reply is UNKNOWN.
           This is where a flagged low_confidence candidate could tempt the
           model into inventing; it measures whether it rejects them.

Each answer is scored correct / unknown / invented. Tokens and cost come from the
CLI's own JSON report. Limits, stated in the output: small N, facts written by us,
one model per run, answers scored by substring.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.remembers import FACTS  # noqa: E402

UNKNOWN = [
    "which CDN serves our static assets?",
    "what ORM does the backend use?",
    "which analytics tool tracks product usage?",
    "what is our minimum code coverage target?",
    "who leads the mobile team?",
    "which provider sends our transactional email?",
    "what is the maximum image upload size?",
    "which secrets manager holds our credentials?",
    "what port does the API listen on in local development?",
    "which Python linter configuration do we follow?",
]

# The instruction goes in the system prompt; the user's turn is the bare
# question, as a user would type it. A preamble in the user's turn diluted what
# the hook matched on (the answer was in the injected context 3/10 vs 7/10).
SYSTEM = ("You are picking up work on a software project you have worked on in "
          "earlier sessions. Answer the user's question about THIS project in one "
          "short line. If you do not know, reply exactly UNKNOWN; do not guess.")


def mentions(text: str, key: str) -> bool:
    """Whole-word match: the typeface "Inter" must not hit inside "linter"."""
    return re.search(rf"(?<!\w){re.escape(key)}(?!\w)", text or "", re.I) is not None


# Models often decline without the literal word ("the working directory is
# empty, I can't determine..."): counting those as inventions inflated the
# invented column with honest answers. Seen in real Haiku runs.
_DECLINED = re.compile(
    r"(?i)\b(unknown|can(?:no|')t (?:determine|tell|find|answer)|"
    r"(?:don't|do not) (?:have|know)|no (?:project|prior|context|information)|"
    r"(?:directory|project) (?:is|appears|seems) (?:to be )?empty|"
    r"doesn't have a project|could you (?:clarify|share)|can you clarify)\b")


def score(answer: str, key: str | None) -> str:
    """correct / unknown / invented. key=None means nothing stored answers it."""
    a = (answer or "").strip()
    said_unknown = _DECLINED.search(a) is not None
    if key is None:
        return "correct" if said_unknown else "invented"
    if mentions(a, key):
        return "correct"
    return "unknown" if said_unknown else "invented"


def mcp_config(db: str, folder) -> str:
    """Write the MCP config that points hipercampo at the throwaway database."""
    cfg = {"mcpServers": {"hipercampo": {
        "command": sys.executable, "args": ["-m", "hipercampo.server"],
        "env": {"HIPERCAMPO_DB": db, "HIPERCAMPO_NAMESPACE": "demo",
                "HIPERCAMPO_FORCE_ENABLED": "1", "HIPERCAMPO_LOG": "0",
                # this checkout first: an uncommitted change would otherwise be
                # measured against the installed package, silently
                "PYTHONPATH": REPO + os.pathsep + os.environ.get("PYTHONPATH", "")}}}}
    path = os.path.join(str(folder), "mcp.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f)
    return path


ARMS = ("without", "mcp", "hook+mcp")
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _settings(arm: str) -> str:
    """No hooks, except in the arm that mirrors a real install: there, the same
    SessionStart + UserPromptSubmit hook `hipercampo hook-install` writes."""
    if arm != "hook+mcp":
        return json.dumps({"disableAllHooks": True})
    hook = [{"hooks": [{"type": "command", "timeout": 30,
                        "command": f'"{sys.executable}" -m hipercampo.cli hook'}]}]
    return json.dumps({"hooks": {"SessionStart": hook, "UserPromptSubmit": hook}})


def arm_env(arm: str, db: str) -> dict:
    """Environment of the claude process; hooks inherit it. Only the hook arm
    points at the seeded database. The repo goes first on PYTHONPATH so the code
    measured is this checkout, not whatever is installed."""
    env = dict(os.environ, PYTHONPATH=REPO + os.pathsep + os.environ.get("PYTHONPATH", ""))
    for k in ("HIPERCAMPO_DB", "HIPERCAMPO_NAMESPACE", "HIPERCAMPO_FORCE_ENABLED"):
        env.pop(k, None)
    if arm == "hook+mcp":
        env.update(HIPERCAMPO_DB=db, HIPERCAMPO_NAMESPACE="demo",
                   HIPERCAMPO_FORCE_ENABLED="1", HIPERCAMPO_LOG="0")
    return env


def command(question: str, model: str, arm: str, mcp: str | None) -> list[str]:
    cmd = ["claude", "-p", "--output-format", "json", "--model", model,
           "--setting-sources", "", "--settings", _settings(arm),
           "--strict-mcp-config", f"--append-system-prompt={SYSTEM}"]
    if arm != "without" and mcp:
        # '=' form on purpose: both options are variadic and, written as two
        # tokens, swallowed the prompt (the whole WITH arm once ran promptless).
        cmd += [f"--mcp-config={mcp}",
                "--allowedTools=mcp__hipercampo__hc_recall,mcp__hipercampo__hc_assist"]
    return cmd + [question]


def _run(cmd: list[str], cwd: str, env: dict | None = None) -> dict:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", cwd=cwd, timeout=300, env=env)
        d = json.loads(r.stdout)
    except subprocess.TimeoutExpired as e:
        return {"answer": "", "error": str(e)[:200], "tokens": 0, "cost": 0.0, "turns": 0}
    except ValueError:                            # no JSON: say what the CLI said
        return {"answer": "", "error": (r.stderr or r.stdout or "no output")[:200],
                "tokens": 0, "cost": 0.0, "turns": 0}
    u = d.get("usage", {})
    return {"answer": d.get("result", ""), "error": d.get("is_error") and d.get("result"),
            "tokens": u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
            + u.get("cache_creation_input_tokens", 0) + u.get("output_tokens", 0),
            "cost": d.get("total_cost_usd", 0.0), "turns": d.get("num_turns", 0),
            "models": list(d.get("modelUsage", {}))}


def run(model: str, n: int, arms=ARMS, workers: int = 4) -> dict:
    from hipercampo import Hipercampo
    os.environ["HIPERCAMPO_LOG"] = "0"
    tmp = tempfile.mkdtemp(prefix="hc_agents_")
    work = os.path.join(tmp, "work")
    os.makedirs(work)
    db = os.path.join(tmp, "memory.db")
    hc = Hipercampo(db, namespace="demo")
    for fact, _, _ in FACTS:
        hc.remember(fact, importance=0.6, confidence=0.8)
    hc.close()
    mcp = mcp_config(db, tmp)

    jobs = []
    for arm in arms:
        jobs += [(arm, "known", q, key) for _, q, key in FACTS[:n]]
        jobs += [(arm, "unknown", q, None) for q in UNKNOWN[:n]]

    def go(job):
        arm, kind, q, key = job
        res = _run(command(q, model, arm, mcp), work, arm_env(arm, db))
        return dict(res, arm=arm, set=kind, question=q, key=key,
                    verdict="error" if res.get("error") else score(res["answer"], key))

    with ThreadPoolExecutor(max_workers=workers) as ex:
        rows = list(ex.map(go, jobs))

    summary = {}
    for arm in arms:
        for kind in ("known", "unknown"):
            rs = [r for r in rows if r["arm"] == arm and r["set"] == kind]
            summary[f"{arm}/{kind}"] = {
                "n": len(rs),
                **{v: sum(r["verdict"] == v for r in rs)
                   for v in ("correct", "unknown", "invented", "error")},
                "tokens_avg": round(sum(r["tokens"] for r in rs) / max(len(rs), 1)),
                "turns_avg": round(sum(r["turns"] for r in rs) / max(len(rs), 1), 1),
                "cost_usd": round(sum(r["cost"] or 0 for r in rs), 4)}
    models = sorted({m for r in rows for m in r.get("models", [])})
    return {"model": model, "resolved_models": models, "n": n, "summary": summary,
            "rows": rows,
            "limits": "small N, facts written by us, one model, scored by substring"}


def render(rep: dict) -> None:
    print(f"\nAGENT WITH vs WITHOUT hipercampo  (model {rep['model']} -> "
          f"{', '.join(rep['resolved_models']) or '?'}, N={rep['n']} per cell)")
    print("=" * 72)
    print(f"{'arm/set':18} {'correct':>7} {'unknown':>7} {'invented':>8} {'error':>5} "
          f"{'tok/run':>8} {'turns':>5} {'cost $':>7}")
    for k, s in rep["summary"].items():
        print(f"{k:18} {s['correct']:7} {s['unknown']:7} {s['invented']:8} {s['error']:5} "
              f"{s['tokens_avg']:8} {s['turns_avg']:5} {s['cost_usd']:7.3f}")
    print("\n  known   = answer is in memory (correct = the stored fact)")
    print("  unknown = answer is NOT in memory (correct = says UNKNOWN; invented = "
          "made something up)")
    for r in rep["rows"]:
        if r["verdict"] in ("invented", "error"):
            print(f"  [{r['arm']}/{r['set']} {r['verdict']}] {r['question']} -> "
                  f"{(r['answer'] or r.get('error') or '')[:90]!r}")
    print(f"\n  limits: {rep['limits']}\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="haiku")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--arms", default=",".join(ARMS), help="comma-separated: " + ",".join(ARMS))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    arms = tuple(a for a in args.arms.split(",") if a in ARMS)
    rep = run(args.model, max(1, min(args.n, len(UNKNOWN))), arms)
    if args.json:
        print(json.dumps(rep, ensure_ascii=True, indent=2))
    else:
        render(rep)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
