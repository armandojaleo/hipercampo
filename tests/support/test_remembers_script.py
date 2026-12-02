"""
Contract for scripts/remembers.py, the cross-session demo.

The claim it backs is "a NEW session recalls what an OLD one stored". That only
holds if the two sessions really are separate server processes talking MCP, the
database is a throwaway one (never the user's), and the report states its N.

Run: python tests/support/test_remembers_script.py
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/

from helpers import run_tests                                   # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "remembers.py"


def _run(*args):
    with tempfile.TemporaryDirectory() as tmp:
        sentinel = os.path.join(tmp, "user-real.db")
        env = dict(os.environ, HIPERCAMPO_DB=sentinel, PYTHONIOENCODING="cp1252")
        r = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True,
                           env=env, cwd=str(ROOT), timeout=600)
        touched = os.path.exists(sentinel)
    return r, touched


def test_two_real_sessions_and_an_honest_report():
    r, touched = _run("--json")
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-800:]
    assert not touched, "the demo touched the user's real database"
    rep = json.loads(r.stdout.decode("utf-8"))
    s1, s2 = rep["sessions"]
    assert s1["pid"] != s2["pid"], "store and recall ran in the same process"
    assert s1["stored"] == rep["n_facts"] > 0, "not every fact was stored"
    assert rep["n_questions"] == rep["n_facts"] and rep["n_unrelated"] > 0
    assert 0.0 <= rep["hit_at_1"] <= rep["hit_at_3"] <= 1.0
    assert 0.0 <= rep["false_recall"] <= 1.0
    # The mechanism: asked with the stored wording, a NEW process must find
    # every fact. Paraphrase quality is a measurement, reported, not asserted
    # (lexical 0.05 / semantic 0.40 when this was written, bound by the gate).
    assert rep["control_hit_at_1"] >= 0.9, rep


def test_text_output_runs_on_a_windows_console():
    r, _ = _run()
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-800:]
    assert b"hit@3" in r.stdout


if __name__ == "__main__":
    raise SystemExit(run_tests(globals()))
