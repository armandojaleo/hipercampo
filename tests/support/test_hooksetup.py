"""
`hipercampo hook-install`: writing the SYNAPTIC hook into settings.json.

Found live, 2026-09-18: a session opened in an old project, enabled and with
the MCP server registered, still had no idea hipercampo existed — nothing had
ever called `hipercampo hook`, because the SessionStart/UserPromptSubmit hook
from docs/INSTALL.md had never been hand-copied into anyone's settings.json.
This covers the fix: `install_hook` must be additive (never clobber existing
hooks or other top-level keys) and idempotent (never duplicate on a second run).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/
from helpers import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT))
from hipercampo.support import hooksetup  # noqa: E402

_ALL = ["SessionStart", "UserPromptSubmit", "PreCompact", "SessionEnd", "PreToolUse"]


def test_project_scope_creates_settings_from_scratch(tmp_path):
    result = hooksetup.install_hook("project", str(tmp_path))
    assert result["installed"] == _ALL
    assert result["already_present"] == []

    written = json.loads((tmp_path / ".claude" / "settings.json").read_text("utf-8"))
    for event in _ALL[:-1]:
        cmds = [h["command"] for g in written["hooks"][event] for h in g["hooks"]]
        assert "python -m hipercampo.cli hook" in cmds
    # The reflex hook runs before every action: isolated Python, by file path,
    # never the package (numpy), and only for the tools a reflex can watch.
    [group] = written["hooks"]["PreToolUse"]
    [entry] = group["hooks"]
    assert " -I " in entry["command"] and entry["command"].endswith('reflexhook.py"'), entry
    assert set(group["matcher"].split("|")) == {"Bash", "PowerShell", "Write", "Edit",
                                                "MultiEdit", "NotebookEdit"}, group


def test_preserves_unrelated_hooks_and_keys(tmp_path):
    settings = tmp_path / ".claude"
    settings.mkdir(parents=True)
    original = {
        "permissions": {"allow": ["Bash(ls)"]},
        "hooks": {
            "PostToolUse": [{"matcher": "Write",
                             "hooks": [{"type": "command", "command": "echo hi"}]}],
        },
    }
    (settings / "settings.json").write_text(json.dumps(original), encoding="utf-8")

    hooksetup.install_hook("project", str(tmp_path))

    written = json.loads((settings / "settings.json").read_text("utf-8"))
    assert written["permissions"] == {"allow": ["Bash(ls)"]}
    assert written["hooks"]["PostToolUse"] == original["hooks"]["PostToolUse"]
    assert "SessionStart" in written["hooks"]
    assert "UserPromptSubmit" in written["hooks"]


def test_idempotent_second_run_does_not_duplicate(tmp_path):
    hooksetup.install_hook("project", str(tmp_path))
    result = hooksetup.install_hook("project", str(tmp_path))

    assert result["installed"] == []
    assert set(result["already_present"]) == set(_ALL)

    written = json.loads((tmp_path / ".claude" / "settings.json").read_text("utf-8"))
    for event in _ALL:
        assert len(written["hooks"][event]) == 1, (
            f"{event} was duplicated on a second install: {written['hooks'][event]}")


def test_hook_installed_true_only_when_both_events_present(tmp_path):
    assert hooksetup.hook_installed("project", str(tmp_path)) is False
    hooksetup.install_hook("project", str(tmp_path))
    assert hooksetup.hook_installed("project", str(tmp_path)) is True


def test_hook_installed_false_on_missing_settings_file(tmp_path):
    assert hooksetup.hook_installed("project", str(tmp_path / "nowhere")) is False


def test_loose_match_recognises_a_differently_spelled_existing_command(tmp_path):
    """A hook that already calls hipercampo, just spelled differently (a full
    interpreter path, or `hipercampo hook` without `-m`), must count as already
    installed — not get a second, redundant entry appended next to it."""
    settings = tmp_path / ".claude"
    settings.mkdir(parents=True)
    existing = {
        "hooks": {
            "SessionStart": [{"hooks": [{"type": "command",
                                         "command": "hipercampo hook"}]}],
            "UserPromptSubmit": [{"hooks": [{"type": "command",
                                             "command":
                                                 "/usr/bin/python3 -m hipercampo.cli hook"}]}],
        }
    }
    (settings / "settings.json").write_text(json.dumps(existing), encoding="utf-8")

    result = hooksetup.install_hook("project", str(tmp_path))

    # Only the two read-side events were there: the write side is added,
    # the existing entries are left alone.
    assert result["installed"] == ["PreCompact", "SessionEnd", "PreToolUse"]
    assert set(result["already_present"]) == {"SessionStart", "UserPromptSubmit"}


def test_an_install_from_before_checkpoints_reports_itself_incomplete(tmp_path):
    """Installs made before PreCompact/SessionEnd existed only READ the
    memory: nothing ever saved where a session left off. `hook_installed`
    must say so, or `enable` would never offer the upgrade."""
    settings = tmp_path / ".claude"
    settings.mkdir(parents=True)
    old = {"hooks": {e: [{"hooks": [{"type": "command",
                                     "command": "python -m hipercampo.cli hook"}]}]
                     for e in ("SessionStart", "UserPromptSubmit")}}
    (settings / "settings.json").write_text(json.dumps(old), encoding="utf-8")
    assert hooksetup.hook_installed("project", str(tmp_path)) is False


def test_an_install_from_before_reflexes_reports_itself_incomplete(tmp_path):
    """Installs made before reflexes have the four session hooks and no
    PreToolUse: a learned reflex would never speak. `enable` must offer the
    upgrade, and the upgrade adds only what is missing."""
    settings = tmp_path / ".claude"
    settings.mkdir(parents=True)
    old = {"hooks": {e: [{"hooks": [{"type": "command",
                                     "command": "python -m hipercampo.cli hook"}]}]
                     for e in _ALL[:-1]}}
    (settings / "settings.json").write_text(json.dumps(old), encoding="utf-8")
    assert hooksetup.hook_installed("project", str(tmp_path)) is False
    assert hooksetup.install_hook("project", str(tmp_path))["installed"] == ["PreToolUse"]
    assert hooksetup.hook_installed("project", str(tmp_path)) is True


def test_a_bom_settings_file_is_read_not_replaced(tmp_path):
    """Windows editors and PowerShell 5.1 write UTF-8 WITH a BOM. Reading that
    as plain utf-8 failed to parse, the failure was treated as "no file", and
    the write replaced the user's settings.json with only our hooks: their
    permissions and model gone, reported as a success."""
    settings = tmp_path / ".claude"
    settings.mkdir()
    (settings / "settings.json").write_bytes(
        b'\xef\xbb\xbf{"permissions": {"allow": ["Bash(git:*)"]}, "model": "opus"}')

    hooksetup.install_hook("project", str(tmp_path))

    written = json.loads((settings / "settings.json").read_text("utf-8-sig"))
    assert written["permissions"] == {"allow": ["Bash(git:*)"]}, written
    assert written["model"] == "opus", written
    assert "SessionStart" in written["hooks"]


def test_an_unparseable_settings_file_is_refused_and_left_intact(tmp_path):
    """A file we cannot read is not an empty file. Overwriting it destroys
    whatever the user had in it; refusing costs them one fix and a rerun."""
    import pytest
    settings = tmp_path / ".claude"
    settings.mkdir()
    broken = '{"permissions": {"allow": ["Bash(ls)"],}, // trailing comma\n}'
    (settings / "settings.json").write_text(broken, encoding="utf-8")

    with pytest.raises(ValueError, match="settings.json"):
        hooksetup.install_hook("project", str(tmp_path))

    assert (settings / "settings.json").read_text("utf-8") == broken
