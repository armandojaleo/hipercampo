"""
Contract for scripts/tokens.py, the token bill quoted in the README.

The bill only means something if it is reproducible: it must measure against a
database seeded with known facts, never against whatever the user's real database
happens to hold, and it must run on a Windows console (cp1252) without crashing.

Run: python tests/support/test_tokens_script.py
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
SCRIPT = ROOT / "scripts" / "tokens.py"


def _run(*args, encoding="utf-8"):
    with tempfile.TemporaryDirectory() as tmp:
        sentinel = os.path.join(tmp, "user-real.db")
        env = dict(os.environ, HIPERCAMPO_DB=sentinel, PYTHONIOENCODING=encoding,
                   HIPERCAMPO_LOG="0")
        r = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True,
                           env=env, cwd=str(ROOT), timeout=600)
        touched = os.path.exists(sentinel)
    return r, touched


def test_runs_on_a_windows_console():
    r, _ = _run(encoding="cp1252")
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-800:]


def test_render_survives_cp1252_with_a_waste_row():
    # The crash only showed when a row was flagged as waste, so whether the whole
    # script crashed depended on the data. Render a waste row on purpose.
    import io
    sys.path.insert(0, str(ROOT))
    from scripts import tokens
    report = {"method": "test", "tools": {"count": 1, "tokens_per_request": 10},
              "hook": {"average_per_turn": 5, "triggered_turns": "1/1",
                       "false_triggers": 1,
                       "detail": [{"case": "greeting", "tokens": 5, "expected": False,
                                   "waste": True}]},
              "thirty_turn_session": {"tools": 300, "hook": 150, "total": 450}}
    buf = io.BytesIO()
    out = io.TextIOWrapper(buf, encoding="cp1252")
    tokens.render(report, out)
    out.flush()
    assert b"WASTE" in buf.getvalue()


def test_measures_a_seeded_db_not_the_users():
    r, touched = _run("--json")
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-800:]
    assert not touched, "tokens.py read or created the user's real database"
    report = json.loads(r.stdout.decode("utf-8"))
    expected = [row for row in report["hook"]["detail"] if row["expected"]]
    assert expected, "no prompt is expected to trigger memory"
    silent = [row["case"] for row in expected if not row["tokens"]]
    assert not silent, f"prompts that should recall a seeded fact stayed silent: {silent}"


if __name__ == "__main__":
    raise SystemExit(run_tests(globals()))
