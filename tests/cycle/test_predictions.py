"""The hypothesis log: predict before measuring, record what happened, and be
told when a new idea is one already tried.

Why it exists (2026-12-03): in one day three predictions about the engine were
wrong (a general synonym lexicon would help; forgetting was dropping facts;
'same subject' was enough to consolidate), and a conclusion reached in September
(abstention is structural, not a threshold) was re-derived from scratch because
nothing said 'you have been here'. A memory of WHAT is known does not say how
well its owner predicts, nor that an idea already failed."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from hipercampo.cycle.memory import Hipercampo  # noqa: E402
from hipercampo.support import config  # noqa: E402

LEXICON = "un léxico de sinónimos general mejorará la recuperación de sinónimos"


def fresh():
    return Hipercampo(":memory:", namespace="pred")


def test_a_resolved_prediction_feeds_calibration():
    hc = fresh()
    p = hc.predict(LEXICON, because="cubre palabras que el codificador no relaciona",
                   confidence=0.8)
    assert p["id"] and p["status"] == "open"
    r = hc.outcome(p["id"], "wrong", "cubre 2 de 20 pares y hunde el banco 0.742 -> 0.472")
    assert r["resolved"] is True
    cal = r["calibration"]
    assert cal["resolved"] == 1 and cal["hit_rate"] == 0.0
    assert cal["mean_confidence"] == 0.8
    assert cal["overconfidence"] == 0.8          # predicted 80%, scored 0
    assert abs(cal["brier"] - 0.64) < 1e-9


def test_partly_right_counts_half():
    hc = fresh()
    for claim, result in (("a", "right"), ("b", "partly"), ("c", "wrong")):
        pid = hc.predict(f"la hipótesis {claim} se cumple en el banco", confidence=0.5)["id"]
        hc.outcome(pid, result, "medido")
    cal = hc.calibration()
    assert cal["resolved"] == 3 and cal["hit_rate"] == 0.5


def test_a_similar_new_idea_is_told_what_happened_before():
    hc = fresh()
    old = hc.predict(LEXICON, confidence=0.8)["id"]
    hc.outcome(old, "wrong", "cubre 2 de 20 pares y hunde el banco 0.742 -> 0.472")
    again = hc.predict("añadir un léxico de sinónimos de WordNet mejorará los sinónimos")
    seen = again["been_here"]
    assert [b["id"] for b in seen] == [old], seen
    assert seen[0]["status"] == "wrong" and "2 de 20" in seen[0]["outcome"]


def test_an_unrelated_idea_is_not_told_anything():
    hc = fresh()
    old = hc.predict(LEXICON, confidence=0.8)["id"]
    hc.outcome(old, "wrong", "hunde el banco")
    other = hc.predict("el olvido activo reducirá los tokens por pregunta a la mitad")
    assert other["been_here"] == [], other["been_here"]


def test_an_open_similar_prediction_is_pointed_out_too():
    hc = fresh()
    first = hc.predict(LEXICON)["id"]
    second = hc.predict("un léxico general de sinónimos mejorará la recuperación")
    assert [b["id"] for b in second["been_here"]] == [first]
    assert second["been_here"][0]["status"] == "open"


def test_the_prediction_is_a_memory_and_its_outcome_replaces_it():
    hc = fresh()
    pid = hc.predict(LEXICON, confidence=0.8)["id"]
    hits = hc.recall("léxico de sinónimos", k=3, on_abstain="candidates")
    assert any(f"prediction #{pid}" in h["text"] and "open" in h["text"] for h in hits)
    hc.outcome(pid, "wrong", "hunde el banco")
    live = [r["text"] for r in hc.store.all() if not r["superseded"]]
    assert any(f"prediction #{pid}" in t and "WRONG" in t and "hunde el banco" in t
               for t in live), live
    assert not any(f"prediction #{pid}" in t and "(open" in t for t in live), live


def test_outcome_rejects_unknown_results_and_ids():
    hc = fresh()
    pid = hc.predict(LEXICON)["id"]
    assert "error" in hc.outcome(pid, "maybe", "x")
    assert "error" in hc.outcome(pid + 99, "right", "x")
    hc.outcome(pid, "right", "x")
    assert "error" in hc.outcome(pid, "wrong", "changed my mind")   # resolved once


def test_spanish_results_are_accepted():
    hc = fresh()
    pid = hc.predict(LEXICON)["id"]
    assert hc.outcome(pid, "fallida", "x")["status"] == "wrong"


def test_paused_records_nothing():
    hc = fresh()
    previous = config.paused
    config.paused = lambda: True
    try:
        r = hc.predict(LEXICON)
    finally:
        config.paused = previous
    assert r.get("paused") is True
    assert hc.calibration()["open"] == 0


def test_predictions_stay_in_their_project(tmp_path):
    db = str(tmp_path / "shared.db")
    a = Hipercampo(db, namespace="a")
    b = Hipercampo(db, namespace="b")            # same file, another project
    try:
        pid = a.predict(LEXICON)["id"]
        assert "error" in b.outcome(pid, "right", "x")
        assert b.calibration()["open"] == 0
        assert a.calibration()["open"] == 1
    finally:
        a.close()
        b.close()
