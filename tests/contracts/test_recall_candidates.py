"""
hc_recall is an EXPLICIT question: when the gate abstains, it hands back the best
candidates flagged low_confidence instead of [], and the model judges them.

Measured before this existed (scripts/remembers.py, N=20): paraphrased questions
got hit@1 0.05 lexical while the right fact sat in the top 3 for 15 of 20. The
gate is still right for the HOOK (nobody asked there), so Hipercampo.recall keeps
abstaining by default and only the explicit tool opts in.

Run: python tests/contracts/test_recall_candidates.py
"""

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/

from helpers import run_tests                                   # noqa: E402

from hipercampo import Hipercampo                               # noqa: E402

FACTS = [
    "We deploy the API to Fly.io in the Frankfurt region.",
    "The database is PostgreSQL 16; we dropped MySQL in March because of JSON support.",
    "Payments go through Stripe Checkout; we never store card numbers ourselves.",
    "Logs are kept 30 days in Loki, then deleted for GDPR reasons.",
    "The weekly release goes out on Tuesdays after the QA sign-off.",
]
PARAPHRASE = "how long is log retention?"          # gated out before (best < floor)


def _hc(tmp: str) -> Hipercampo:
    hc = Hipercampo(os.path.join(tmp, "c.db"), namespace="cand")
    for f in FACTS:
        hc.remember(f, importance=0.6, confidence=0.8)
    return hc


def test_default_recall_still_abstains():
    with tempfile.TemporaryDirectory() as tmp:
        hc = _hc(tmp)
        try:
            assert hc.recall(PARAPHRASE, k=3) == [], "the hook's behaviour changed"
        finally:
            hc.close()


def test_explicit_recall_returns_flagged_candidates_unreinforced():
    with tempfile.TemporaryDirectory() as tmp:
        hc = _hc(tmp)
        try:
            before = {r["id"]: r["strength"] for r in hc.store.all(only_active=False)}
            got = hc.recall(PARAPHRASE, k=3, on_abstain="candidates")
            assert got, "explicit recall still came back empty"
            assert all(r.get("low_confidence") is True for r in got), got
            assert any("Loki" in r["text"] for r in got), got
            after = {r["id"]: r["strength"] for r in hc.store.all(only_active=False)}
            assert before == after, "a low-confidence candidate was reinforced"
        finally:
            hc.close()


def test_confident_answers_are_not_flagged():
    with tempfile.TemporaryDirectory() as tmp:
        hc = _hc(tmp)
        try:
            got = hc.recall(FACTS[0], k=1, on_abstain="candidates")
            assert got and "low_confidence" not in got[0], got
        finally:
            hc.close()


def test_the_mcp_tool_opts_in():
    import inspect
    import hipercampo.server as server
    src = inspect.getsource(server.hc_recall)
    assert 'on_abstain="candidates"' in src, "hc_recall does not ask for candidates"


if __name__ == "__main__":
    raise SystemExit(run_tests(globals()))
