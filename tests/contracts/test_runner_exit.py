"""
Contract: a test file run as a script exits non-zero when its tests fail.

CI runs every file that has a `__main__` block as `python tests/.../test_x.py`
and trusts the exit code. `run_tests` returns the verdict; a file that calls it
and drops the result prints FAIL and exits 0. Six did (2026-12-02), so a
failure in any of them would have shipped with a green build. Found by breaking
the code on purpose and seeing the suite stay "green".

Each file is run with HC_TEST_FORCE_FAIL=1, which makes `run_tests` report a
failure without running a test: what is checked is the plumbing to the exit
code, not the tests.

Run: python tests/contracts/test_runner_exit.py
"""

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/

from helpers import ROOT, run_tests                             # noqa: E402

TESTS = ROOT / "tests"
ME = Path(__file__).resolve()


def _script_files() -> list[Path]:
    """Files CI runs as scripts and that report through run_tests."""
    out = []
    for p in sorted(TESTS.rglob("test_*.py")):
        text = p.read_text(encoding="utf-8")
        if p.resolve() != ME and "__main__" in text and "run_tests(" in text:
            out.append(p)
    return out


def test_there_are_files_to_check():
    # Check the check: a walk that finds nothing passes while checking nothing.
    assert len(_script_files()) >= 20, _script_files()


def test_every_script_test_file_exits_nonzero_when_its_tests_fail():
    env = dict(os.environ, HC_TEST_FORCE_FAIL="1", HIPERCAMPO_LOG="0",
               PYTHONIOENCODING="utf-8")
    silent = []
    for p in _script_files():
        r = subprocess.run([sys.executable, str(p)], cwd=ROOT, env=env,
                           capture_output=True, text=True, timeout=120)
        if r.returncode == 0:
            silent.append(p.relative_to(ROOT).as_posix())
    assert not silent, f"these print FAIL and exit 0: {silent}"


if __name__ == "__main__":
    raise SystemExit(run_tests(dict(globals())))
