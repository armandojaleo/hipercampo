"""
Export/import of the hypothesis log: a prediction made on one machine and
measured on another is still ONE prediction, with one score.

Why this exists: `hipercampo export` carried memories, facts and links. The
predictions table did not travel, so a second machine got the prediction's
MEMORY ("prediction #3 (open, 70%) ...") with no row behind it: hc_outcome(3)
there answered "no prediction #3", or resolved a different prediction that
happened to hold id 3 locally. Calibration silently restarted from zero on
every machine.

What is guarded, in order of how much it would hurt:
  - A RESOLVED PREDICTION NEVER GOES BACK TO OPEN, whatever order the logs are
    imported in. An old export re-imported for years must not undo a result.
  - IMPORTING TWICE CHANGES NOTHING.
  - THE NUMBER THE AGENT SEES POINTS AT THE RIGHT ROW. Ids differ between
    machines; when the source id is taken locally the prediction gets a new
    one and the report says so, and hc_outcome echoes the claim it resolved.

Run:  python tests/storage/test_exchange_predictions.py
"""

import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/
from helpers import run_tests  # noqa: E402

from hipercampo.cycle.memory import Hipercampo  # noqa: E402
from hipercampo.storage import exchange  # noqa: E402

_NS = "proj"
LEXICON = "a general synonym lexicon will improve synonym recall"
FORGET = "active forgetting will halve the tokens spent per question"


def _paths(tmp_path):
    return str(tmp_path / "a.db"), str(tmp_path / "b.db"), str(tmp_path / "log.jsonl")


def _rows(path, namespace=_NS):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in db.execute(
            "SELECT * FROM predictions WHERE namespace=? ORDER BY id", (namespace,))]
    finally:
        db.close()


def _with(path, fn, namespace=_NS):
    hc = Hipercampo(path, namespace=namespace)
    try:
        return fn(hc)
    finally:
        hc.close()


def _seed(a):
    """Machine A: one prediction measured wrong, one still open."""
    def go(hc):
        p = hc.predict(LEXICON, because="covers words the encoder misses", confidence=0.8)
        hc.outcome(p["id"], "wrong", "covers 2 of 20 pairs and sinks the bench")
        hc.predict(FORGET, confidence=0.6)
    _with(a, go)


def test_predictions_travel_with_their_score(tmp_path):
    a, b, out = _paths(tmp_path)
    _seed(a)
    summary = exchange.export_to(out, a)
    assert summary.get("prediction") == 2, summary

    report = exchange.import_from(out, b, namespace=_NS, dry_run=False)

    assert report["predictions"]["new"] == 2, report
    got = {(r["claim"], r["status"], r["confidence"], r["outcome"]) for r in _rows(b)}
    want = {(r["claim"], r["status"], r["confidence"], r["outcome"]) for r in _rows(a)}
    assert got == want, got ^ want
    cal_a = _with(a, lambda hc: hc.calibration())
    cal_b = _with(b, lambda hc: hc.calibration())
    for key in ("resolved", "open", "hit_rate", "brier"):
        assert cal_a.get(key) == cal_b.get(key), (key, cal_a, cal_b)


def test_the_prediction_points_at_its_own_memory(tmp_path):
    """memory_id is a local id: it must be re-resolved through the memory's uid,
    never copied, or it points at a stranger."""
    a, b, out = _paths(tmp_path)
    _with(b, lambda hc: [hc.remember(f"an unrelated note number {i} about nginx")
                         for i in range(5)])           # offsets B's memory ids
    _seed(a)
    exchange.export_to(out, a)
    exchange.import_from(out, b, namespace=_NS, dry_run=False)

    rows = _rows(b)
    assert len(rows) == 2, "nothing arrived, so this test would check nothing"
    db = sqlite3.connect(b)
    try:
        for r in rows:
            assert r["memory_id"] is not None, r
            text = db.execute("SELECT text FROM memories WHERE id=?",
                              (r["memory_id"],)).fetchone()[0]
            assert r["claim"] in text, (r, text)
    finally:
        db.close()


def test_importing_twice_changes_nothing(tmp_path):
    a, b, out = _paths(tmp_path)
    _seed(a)
    exchange.export_to(out, a)
    exchange.import_from(out, b, namespace=_NS, dry_run=False)
    before = _rows(b)
    report = exchange.import_from(out, b, namespace=_NS, dry_run=False)
    assert report["predictions"] == {"new": 0, "resolved": 0, "unchanged": 2,
                                     "renumbered": {}}, report
    assert _rows(b) == before


def test_a_result_measured_elsewhere_lands_and_an_old_log_cannot_undo_it(tmp_path):
    a, b, out = _paths(tmp_path)
    old = out + ".old"
    pid = _with(a, lambda hc: hc.predict(FORGET, confidence=0.6)["id"])
    exchange.export_to(old, a)                         # still open here
    exchange.import_from(old, b, namespace=_NS, dry_run=False)

    _with(a, lambda hc: hc.outcome(pid, "right", "tokens fell from 900 to 410"))
    exchange.export_to(out, a)
    report = exchange.import_from(out, b, namespace=_NS, dry_run=False)
    assert report["predictions"]["resolved"] == 1, report
    [row] = _rows(b)
    assert (row["status"], row["outcome"]) == ("right", "tokens fell from 900 to 410")

    report = exchange.import_from(old, b, namespace=_NS, dry_run=False)
    [row] = _rows(b)
    assert row["status"] == "right", "an old export reopened a measured prediction"
    assert report["predictions"]["resolved"] == 0, report


def test_two_different_results_keep_the_later_one_and_say_so(tmp_path):
    """Measured on both machines with different verdicts: the later measurement
    wins, and the overwrite is reported, never applied in silence."""
    a, b, out = _paths(tmp_path)
    pid = _with(a, lambda hc: hc.predict(FORGET, confidence=0.6)["id"])
    exchange.export_to(out, a)
    exchange.import_from(out, b, namespace=_NS, dry_run=False)
    [local] = _rows(b)
    _with(b, lambda hc: hc.outcome(local["id"], "partly", "only on long sessions"))
    _with(a, lambda hc: hc.outcome(pid, "wrong", "no change at all"))
    db = sqlite3.connect(a)                            # A measured later
    db.execute("UPDATE predictions SET resolved_at = resolved_at + 100")
    db.commit()
    db.close()

    exchange.export_to(out, a)
    report = exchange.import_from(out, b, namespace=_NS, dry_run=False)
    [row] = _rows(b)
    assert row["status"] == "wrong", row
    assert any(o.get("field") == "prediction" for o in report["overwrites"]), report


def test_a_taken_id_is_renumbered_and_reported(tmp_path):
    a, b, out = _paths(tmp_path)
    _with(b, lambda hc: hc.predict("the cache will cut latency in half"))   # B's #1
    src = _with(a, lambda hc: hc.predict(LEXICON)["id"])                    # A's #1
    exchange.export_to(out, a)
    report = exchange.import_from(out, b, namespace=_NS, dry_run=False)
    new = report["predictions"]["renumbered"].get(str(src))
    assert new and new != src, report
    r = _with(b, lambda hc: hc.outcome(new, "wrong", "sank the bench"))
    assert r["claim"] == LEXICON, r


def test_a_free_id_is_kept(tmp_path):
    a, b, out = _paths(tmp_path)
    src = _with(a, lambda hc: hc.predict(LEXICON)["id"])
    exchange.export_to(out, a)
    report = exchange.import_from(out, b, namespace=_NS, dry_run=False)
    assert report["predictions"]["renumbered"] == {}, report
    assert _rows(b)[0]["id"] == src


def test_forged_or_malformed_predictions_are_refused(tmp_path):
    a, b, out = _paths(tmp_path)
    good = {"t": "prediction", "namespace": _NS, "claim": LEXICON, "because": "",
            "confidence": 0.7, "created": 1000.0, "status": "open"}
    good["uid"] = exchange.prediction_uid(_NS, LEXICON, 1000.0)
    with open(out, "w", encoding="utf-8") as f:
        f.write(json.dumps({"hipercampo": exchange.FORMAT}) + "\n")
        for rec in (dict(good, claim="something else entirely"),   # uid mismatch
                    dict(good, status="maybe"),
                    dict(good, confidence="<b>"),
                    dict(good, confidence=float("nan")),
                    dict(good, outcome=["x"]),
                    good):
            f.write(json.dumps(rec) + "\n")
    report = exchange.import_from(out, b, namespace=_NS, dry_run=False)
    assert report["invalid"] == 5, report
    assert report["predictions"]["new"] == 1, report


def test_other_contexts_and_dry_runs_write_nothing(tmp_path):
    a, b, out = _paths(tmp_path)
    _seed(a)
    exchange.export_to(out, a)
    report = exchange.import_from(out, b, namespace="elsewhere", dry_run=False)
    assert report["skipped_namespaces"].get(_NS), report
    report = exchange.import_from(out, b, namespace=_NS, dry_run=True)
    assert report["predictions"]["new"] == 2, report
    assert _rows(b) == []


if __name__ == "__main__":
    raise SystemExit(run_tests(globals()))
