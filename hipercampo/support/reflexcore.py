"""What a reflex IS, shared by the engine (cycle/reflexes.py) and the hook that
runs before every action (reflexhook.py).

STANDARD LIBRARY ONLY, and no relative imports. The hook loads this file by
path so it never imports the `hipercampo` package: that pulls numpy and the
whole memory cycle (~400 ms), and the hook runs before every single command.
tests/cycle/test_reflexes.py checks the hook stays off the engine.
"""

import json
import os
import re

# Which part of each tool's input IS the action. A Write's action is the text it
# writes; a command's is the command line.
_FIELDS = {"Bash": ("command",), "PowerShell": ("command",), "Write": ("content",),
           "Edit": ("new_string",), "NotebookEdit": ("new_source",)}
TOOLS = tuple(_FIELDS) + ("MultiEdit",)
DEFAULT_TOOLS = ("Bash", "PowerShell")

MAX_PATTERN = 300
MAX_TEXT = 20_000              # what is matched: enough for any real command
COOLDOWN_S = 1800              # once per session per reflex, again after 30 min


def action_text(tool: str, tool_input) -> str:
    if not isinstance(tool_input, dict):
        return ""
    if tool == "MultiEdit":
        edits = tool_input.get("edits")
        parts = [e.get("new_string", "") for e in edits if isinstance(e, dict)] \
            if isinstance(edits, list) else []
    else:
        parts = [tool_input.get(f, "") for f in _FIELDS.get(tool, ())]
    return "\n".join(p for p in parts if isinstance(p, str))[:MAX_TEXT]


def compile_trigger(pattern: str) -> "re.Pattern":
    """Raises ValueError with the reason a trigger cannot be used."""
    if not isinstance(pattern, str) or not pattern.strip():
        raise ValueError("the trigger is empty")
    if len(pattern) > MAX_PATTERN:
        raise ValueError(f"the trigger is longer than {MAX_PATTERN} characters")
    try:
        rx = re.compile(pattern)
    except re.error as e:
        raise ValueError(f"the trigger is not a valid regular expression: {e}") from None
    if rx.search("") is not None:
        raise ValueError("the trigger matches the empty string, so it matches everything")
    return rx


def parse_tools(tools) -> tuple:
    if not tools:
        return DEFAULT_TOOLS
    items = tools.split(",") if isinstance(tools, str) else list(tools)
    out = tuple(t.strip() for t in items if isinstance(t, str) and t.strip())
    bad = [t for t in out if t not in TOOLS]
    if bad or not out:
        raise ValueError(f"unknown tools {bad}; valid: {list(TOOLS)}")
    return out


def in_place(where: str, cwd: str) -> bool:
    """`where` is a fragment of the project path; empty means everywhere."""
    if not where:
        return True
    norm = lambda p: os.path.normcase(str(p or "")).replace("\\", "/")  # noqa: E731
    return norm(where) in norm(cwd)


def applies(tools: str, where: str, tool: str, cwd: str) -> bool:
    return tool in (tools or "").split(",") and in_place(where or "", cwd)


def transcripts_root() -> str:
    return os.environ.get("HIPERCAMPO_TRANSCRIPTS") or os.path.join(
        os.path.expanduser("~"), ".claude", "projects")


def recent_actions(tools, limit: int = 3000) -> list:
    """The most recent tool actions in Claude Code's saved sessions on this
    machine, newest files first: [(tool, text, cwd)]. Read locally to judge a
    trigger, never stored. A call copied into a resumed session counts once."""
    root = transcripts_root()
    files = []
    for dirpath, _dirs, names in os.walk(root):
        for n in names:
            if n.endswith(".jsonl"):
                p = os.path.join(dirpath, n)
                try:
                    files.append((os.path.getmtime(p), p))
                except OSError:
                    pass
    files.sort(reverse=True)
    out, seen = [], set()
    for _mtime, path in files:
        try:
            fh = open(path, encoding="utf-8", errors="replace")
        except OSError:
            continue
        with fh:
            for line in fh:
                if '"tool_use"' not in line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                content = (rec.get("message") or {}).get("content")
                if not isinstance(content, list):
                    continue
                for c in content:
                    if not (isinstance(c, dict) and c.get("type") == "tool_use"
                            and c.get("name") in tools):
                        continue
                    text = action_text(c["name"], c.get("input"))
                    # A resumed session copies its calls with the same id; two
                    # real pushes are two actions even with the same text.
                    key = c.get("id") or (c["name"], text)
                    if text and key not in seen:
                        seen.add(key)
                        out.append((c["name"], text, str(rec.get("cwd") or "")))
        if len(out) >= limit:
            break
    return out[:limit]
