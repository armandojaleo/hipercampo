"""Contrato y evidencia del banco de ablaciones cognitivas."""

import copy
import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # repo root: `scripts` is not
#   installed; without this it resolved only under `pip install -e .` (as in CI)

from scripts import ablations  # noqa: E402

_REPORT = None


def report():
    global _REPORT
    if _REPORT is None:
        _REPORT = ablations.run()
    return _REPORT


def test_ablations_measure_real_contribution_and_limits():
    measured = report()
    assert ablations.evaluate(measured) == []
    surprise = measured["surprise"]
    assert surprise["full"]["routine_stored"] < surprise["without_surprise"]["routine_stored"]
    assert surprise["full"]["rare_stored"] is True
    confidence = measured["confidence"]
    assert confidence["full"]["global"] > confidence["without_confidence"]["global"]
    propagation = measured["propagation"]
    assert abs(propagation["full"]["global"]
               - propagation["without_propagation"]["global"]) <= 0.02
    consolidation = measured["consolidation"]
    assert (consolidation["full"]["active_nodes"]
            < consolidation["without_consolidation"]["active_nodes"])
    assert consolidation["full"]["mixed_groups"] == 0
    assert consolidation["full"]["mrr"]["global"] >= 0.80


def test_gate_detects_regression_by_mechanism():
    mutations = []
    broken = copy.deepcopy(report())
    broken["surprise"]["full"]["routine_stored"] = 100
    mutations.append((broken, "surprise"))
    broken = copy.deepcopy(report())
    broken["confidence"]["full"]["global"] = 0.0
    mutations.append((broken, "confidence"))
    broken = copy.deepcopy(report())
    broken["propagation"]["full"]["global"] = 0.0
    mutations.append((broken, "propagation"))
    broken = copy.deepcopy(report())
    broken["consolidation"]["full"]["active_nodes"] = (
        broken["consolidation"]["without_consolidation"]["active_nodes"])
    mutations.append((broken, "consolidation"))
    broken = copy.deepcopy(report())
    broken["consolidation"]["full"]["mixed_groups"] = 1
    mutations.append((broken, "mixed subjects"))
    for candidate, expected in mutations:
        assert any(expected in failure for failure in ablations.evaluate(candidate))


def test_cli_json_exposes_result_and_failures():
    measured = report()
    original = ablations.run
    ablations.run = lambda: measured
    output = io.StringIO()
    try:
        with redirect_stdout(output):
            code = ablations.main(["--check", "--json"])
    finally:
        ablations.run = original
    payload = json.loads(output.getvalue())
    assert code == 0
    assert payload["failures"] == []
    assert set(payload) == {
        "surprise", "confidence", "propagation", "consolidation", "failures"
    }


if __name__ == "__main__":
    failures = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print(f"ok   {name}")
            except Exception as exc:
                failures += 1
                print(f"FAIL {name}: {exc}")
    raise SystemExit(1 if failures else 0)
