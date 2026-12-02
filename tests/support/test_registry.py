"""
The per-project registries next to the .db (enabled projects, paused projects).

An adversarial review found they failed OPEN and raced:
  - any read error other than "missing" was taken as "opt-in never adopted",
    which falls back to "memory exists -> on": a disabled project got another
    project's memories injected while an antivirus held the file;
  - a line written in the ANSI codepage crashed the hook on every prompt;
  - writes truncated in place, so a concurrent reader saw "not paused" about
    10% of the time while another project's pause was being rewritten, and
    twelve concurrent `enable` calls kept as few as ten.
"""

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/
from helpers import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT))
from hipercampo.support import config  # noqa: E402


def _isolate(tmp_path, monkeypatch):
    monkeypatch.setenv("HIPERCAMPO_DB", str(tmp_path / "hipercampo.db"))
    monkeypatch.delenv("HIPERCAMPO_FORCE_ENABLED", raising=False)
    monkeypatch.delenv("HIPERCAMPO_PAUSED", raising=False)


def test_an_unreadable_registry_fails_closed(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    (tmp_path / "hipercampo.db").write_bytes(b"")          # "memory exists" is moot
    # A directory where the file should be: open() raises an OSError that is
    # not FileNotFoundError, like a sharing violation or an ACL problem.
    (tmp_path / "hipercampo.projects").mkdir()
    (tmp_path / "hipercampo.paused_projects").mkdir()
    assert config.project_enabled(str(tmp_path / "proj")) is False
    assert config.paused(str(tmp_path / "proj")) is True


def test_an_ansi_line_does_not_crash_and_the_rest_still_counts(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    good = config._normalise(str(tmp_path / "good"))
    (tmp_path / "hipercampo.projects").write_bytes(
        "c:/users/jos\u00e9/proj\n".encode("cp1252") + (good + "\n").encode("utf-8"))
    assert config.project_enabled(str(tmp_path / "good")) is True


def test_set_reports_what_is_on_disk(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    (tmp_path / "hipercampo.projects").mkdir()             # unwritable as a file
    assert config.set_project_enabled(str(tmp_path / "a"), True) is False


_WORKER = """
import sys
sys.path.insert(0, sys.argv[1])
from hipercampo.support import config
config.set_project_enabled(sys.argv[2], True)
"""


def test_concurrent_enables_are_all_kept(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    dirs = [str(tmp_path / f"p{i}") for i in range(12)]
    procs = [subprocess.Popen([sys.executable, "-c", _WORKER, str(ROOT), d],
                              env=dict(os.environ)) for d in dirs]
    assert all(p.wait(timeout=60) == 0 for p in procs)
    assert sorted(config.enabled_projects() or []) == sorted(
        config._normalise(d) for d in dirs)


_TOGGLER = """
import sys
sys.path.insert(0, sys.argv[1])
from hipercampo.support import config
for i in range(150):
    config.set_paused(i % 2 == 0, sys.argv[2])
"""


def test_a_pause_never_flickers_while_another_is_rewritten(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    b = str(tmp_path / "b")
    config.set_paused(True, b)
    toggler = subprocess.Popen([sys.executable, "-c", _TOGGLER, str(ROOT),
                                str(tmp_path / "a")], env=dict(os.environ))
    misses = reads = 0
    while toggler.poll() is None:
        reads += 1
        misses += not config.paused(b)
    assert reads > 50, "the toggler finished too fast for this to prove anything"
    assert misses == 0, f"paused project read as not paused {misses}/{reads} times"
