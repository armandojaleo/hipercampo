"""
What a long session really costs: context read per API call, from Claude
Code's own transcripts (the `usage` block of every assistant message).

This is the number the bookmark (support/checkpoint.py) is about. Every call
re-reads the whole context, so a session's cost grows with its length; what
hipercampo injects per turn (50-350 tok) is noise next to it. Measured on
2026-11-12, one session went from 43.5k to 155.7k tokens per call over 60
calls. A fresh session starts again near the baseline (system prompt +
tools), and the bookmark is what lets it do that without losing the thread.

Tokens, not money: most of that context is a cache read, billed cheaper.

Usage:
  python scripts/session_cost.py                 # this project's sessions
  python scripts/session_cost.py --dir <path> --last 20
"""
import argparse
import glob
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def _default_dir() -> str:
    # Claude Code names the folder after the project path: E:\a\b -> e--a-b
    cwd = os.path.abspath(os.getcwd())
    slug = cwd.replace(":", "-").replace("\\", "-").replace("/", "-")
    base = os.path.join(os.path.expanduser("~"), ".claude", "projects")
    for name in (slug, slug[0].lower() + slug[1:]):
        if os.path.isdir(os.path.join(base, name)):
            return os.path.join(base, name)
    return os.path.join(base, slug)


def context_per_call(path: str) -> list[int]:
    """Context tokens read by each API call, in order. One message id can
    appear on several rows (one per content block): counted once."""
    seen, out = set(), []
    with open(path, encoding="utf-8") as f:
        for raw in f:
            try:
                row = json.loads(raw)
            except ValueError:
                continue
            if row.get("type") != "assistant":
                continue
            msg = row.get("message") or {}
            usage = msg.get("usage")
            if not usage or msg.get("id") in seen:
                continue
            seen.add(msg.get("id"))
            out.append(usage.get("input_tokens", 0)
                       + usage.get("cache_read_input_tokens", 0)
                       + usage.get("cache_creation_input_tokens", 0))
    return out


SHELL_READ = re.compile(
    r"\b(?:cat|head|tail|less|sed\s+-n\s+\S+|Get-Content)\s+"
    r"(?:-\S+\s+)*([\w./\\:~-]+\.\w{1,6})\b")
READ_TOOLS, SHELL_TOOLS = {"Read"}, {"Bash", "PowerShell"}
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}


def _name(path: str) -> str:
    """A file by its name: Read gives absolute Windows paths, a shell command
    gives relative or /e/... ones. The name is the common ground; two files
    sharing one (two README.md) are counted as one. A proxy, not identity."""
    return path.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1].lower()


def _files(block: dict, tools: set) -> list[str]:
    name, inp = block.get("name"), block.get("input") or {}
    if name not in tools:
        return []
    if name in SHELL_TOOLS:
        return [_name(m) for m in SHELL_READ.findall(inp.get("command", ""))]
    return [_name(inp.get("file_path") or inp.get("notebook_path") or "")]


def compaction_report(rows: list[dict], window: int = 20) -> list[dict]:
    """Each compaction in a transcript: where it happened, how far the context
    dropped, and how many files the next `window` calls read AGAIN that had
    been read before it.

    A re-read is the visible cost of what the summary lost: the model goes back
    for something it once had. It is a proxy, both ways: a file re-read on
    purpose counts, a fact lost and never looked for again does not. A file
    edited after the compaction and then read is checking, not recovering, and
    is left out. It says nothing about whether the work went as well.
    """
    seen_ids, read_before = set(), set()
    calls = 0               # API calls so far (one message id = one call)
    last_ctx = 0
    out, open_ = [], None   # open_: the compaction whose window is running
    for row in rows:
        if row.get("isCompactSummary"):
            open_ = {"at_call": calls, "before": last_ctx, "after": None,
                     "reads_after": 0, "rereads": 0, "reread_files": [],
                     "_left": window, "_edited": set(), "_known": set(read_before)}
            out.append(open_)
            continue
        if row.get("type") != "assistant":
            continue
        msg = row.get("message") or {}
        usage = msg.get("usage")
        if usage and msg.get("id") not in seen_ids:
            seen_ids.add(msg.get("id"))
            calls += 1
            last_ctx = (usage.get("input_tokens", 0)
                        + usage.get("cache_read_input_tokens", 0)
                        + usage.get("cache_creation_input_tokens", 0))
            if open_ is not None:
                if open_["_left"] == 0:     # a call past the window: close it.
                    open_ = None            # (closed here, not at the end of a
                else:                       # row: one call spans several rows)
                    if open_["after"] is None:
                        open_["after"] = last_ctx
                    open_["_left"] -= 1
        live = open_ is not None
        for block in msg.get("content") or []:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            if live:
                open_["_edited"].update(_files(block, EDIT_TOOLS))
            for f in _files(block, READ_TOOLS | SHELL_TOOLS):
                if live:
                    open_["reads_after"] += 1
                    if f in open_["_known"] and f not in open_["_edited"]:
                        open_["rereads"] += 1
                        open_["reread_files"].append(f)
                read_before.add(f)
    for c in out:
        for k in ("_left", "_edited", "_known"):
            c.pop(k, None)
    return out


def _rows(path: str):
    with open(path, encoding="utf-8") as f:
        for raw in f:
            try:
                yield json.loads(raw)
            except ValueError:
                continue


def replay_with_cuts(ctx: list[int], threshold: int, bookmark: int) -> dict:
    """Replay a REAL per-call context series as if the session had been cut
    whenever a call reached `threshold`, and resumed from a bookmark.

    What is real: each call's growth over the previous one (the work done).
    What is modelled: after a cut, the carried-over history is replaced by a
    fresh session's base (the series' first call) plus the bookmark. Never
    below a fresh session, even when the real series drops (compaction).
    What it does NOT say: whether the resumed work goes as well. That needs
    real runs, not a replay.
    """
    if not ctx:
        return {"calls": [], "cuts": 0, "total": 0, "real_total": 0}
    base = ctx[0]
    calls, cuts = [ctx[0]], 0
    for prev, cur in zip(ctx, ctx[1:], strict=False):
        start = calls[-1]
        if start >= threshold:                    # cut: a new session picks up
            start, cuts = base + bookmark, cuts + 1
        calls.append(max(base, start + (cur - prev)))
    return {"calls": calls, "cuts": cuts, "total": sum(calls), "real_total": sum(ctx)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--dir", default=_default_dir())
    ap.add_argument("--last", type=int, default=10, help="most recent sessions")
    ap.add_argument("--min-calls", type=int, default=10)
    ap.add_argument("--cut", type=int, nargs="*", metavar="TOKENS",
                    help="replay each session cut at these context sizes "
                         "(e.g. --cut 80000 100000 120000)")
    ap.add_argument("--bookmark", type=int, default=250,
                    help="bookmark size injected on resume (CHECKPOINT_BUDGET)")
    ap.add_argument("--compactions", action="store_true",
                    help="report each compaction: context drop and re-reads after it")
    ap.add_argument("--window", type=int, default=20,
                    help="calls after a compaction to look for re-reads in")
    args = ap.parse_args(argv)

    files = sorted(glob.glob(os.path.join(args.dir, "*.jsonl")), key=os.path.getmtime)
    if not files:
        print(f"no transcripts in {args.dir}")
        return 1
    print(f"{'session':10} {'calls':>5} {'first':>8} {'last':>8} {'growth':>7} "
          f"{'total read':>11}")
    kept = []
    for path in files[-args.last:]:
        ctx = context_per_call(path)
        if len(ctx) < args.min_calls:
            continue
        kept.append(ctx)
        print(f"{os.path.basename(path)[:8]:10} {len(ctx):5d} {ctx[0]:8d} "
              f"{ctx[-1]:8d} {ctx[-1] / max(ctx[0], 1):6.1f}x {sum(ctx):11d}")
    if args.cut and kept:
        real = sum(sum(c) for c in kept)
        print(f"\ncut and resume with a {args.bookmark}-token bookmark "
              f"(N={len(kept)} real sessions, {real:,} tokens read):")
        for t in args.cut:
            runs = [replay_with_cuts(c, t, args.bookmark) for c in kept]
            total = sum(r["total"] for r in runs)
            print(f"  cut at {t:>7,}: {total:>12,} read  "
                  f"saving {1 - total / real:5.1%}  ({sum(r['cuts'] for r in runs)} cuts)")
        print("  UPPER BOUND: the resumed session's re-reading of files is not in the\n"
              "  replay, nor whether the work goes as well. Tokens read, not money.")
    if args.compactions:
        _print_compactions(files[-args.last:], args.window)
    return 0


def _print_compactions(files: list[str], window: int) -> None:
    print(f"\ncompactions (re-reads in the {window} calls after each):")
    found = 0
    for path in files:
        for c in compaction_report(list(_rows(path)), window):
            found += 1
            names = ", ".join(sorted(set(c["reread_files"]))) or "-"
            after = c["after"] if c["after"] is not None else 0
            print(f"  {os.path.basename(path)[:8]} call {c['at_call']:4d}: "
                  f"{c['before']:>8,} -> {after:>7,}  "
                  f"re-read {c['rereads']}/{c['reads_after']}  ({names})")
    if not found:
        print("  none")
    print("  A re-read is a PROXY for what the summary lost: a deliberate re-check\n"
          "  counts, a lost fact never looked for again does not. N is small.")


if __name__ == "__main__":
    sys.exit(main())
