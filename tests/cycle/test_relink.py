"""
relink: rebuild the association graph against the context's measured noise floor.

Measured on a real memory (1404 memories, 2026-12-01): random pairs reach
similarity p99 0.602, above the fixed LINK_SIMILARITY of 0.58, so 61% of the
lexical links were indistinguishable from noise, and 42% of the consolidation
links (inherited from the knn map) sat below even 0.58.

Run: python tests/cycle/test_relink.py
"""

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/

from helpers import run_tests                                   # noqa: E402

from hipercampo.cycle.memory import Hipercampo                  # noqa: E402
from hipercampo.cycle.tuning import LINK_SIMILARITY             # noqa: E402
from hipercampo.core.encoder import encode_text                 # noqa: E402

TOPICS = ["deploy", "database", "billing", "search", "mobile", "logging",
          "release", "auth", "cache", "queue"]


def _seed(tmp):
    hc = Hipercampo(os.path.join(tmp, "r.db"), namespace="rl")
    for i in range(48):
        t = TOPICS[i % len(TOPICS)]
        hc.remember(f"note {i}: the {t} work item number {i} was reviewed on day {i % 7}",
                    0.6)
    return hc


def _links(hc, typ=None):
    return [e for e in hc.store.links_dump(include_proposed=True)
            if typ is None or e["type"] == typ]


def test_dry_run_reports_and_changes_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        hc = _seed(tmp)
        try:
            before = sorted((e["src"], e["dst"], e["type"]) for e in _links(hc))
            rep = hc.relink(dry_run=True)
            after = sorted((e["src"], e["dst"], e["type"]) for e in _links(hc))
            assert before == after, "a dry run touched the graph"
            for key in ("threshold", "noise_p99", "removed", "added_entity", "dry_run"):
                assert key in rep, rep
            assert rep["threshold"] >= LINK_SIMILARITY, rep
        finally:
            hc.close()


def test_a_link_below_the_noise_floor_goes_and_the_map_stays():
    with tempfile.TemporaryDirectory() as tmp:
        hc = _seed(tmp)
        try:
            a = hc.store.add("pelican feathers in the harbour fog", encode_text(
                "pelican feathers in the harbour fog"), 1.0, 0.6, 0.6)
            b = hc.store.add("quarterly tax filing for the bakery", encode_text(
                "quarterly tax filing for the bakery"), 1.0, 0.6, 0.6)
            hc.store.link(a, b, weight=0.59, type="lexical")         # noise, planted
            hc.store.link(a, b + 0, weight=0.59, type="lexical")
            n_knn = len(_links(hc, "knn"))
            rep = hc.relink(dry_run=False)
            pair = [e for e in _links(hc) if {e["src"], e["dst"]} == {a, b}]
            assert not pair, f"a noise-level link survived: {pair} / {rep}"
            assert len(_links(hc, "knn")) == n_knn, "relink must not touch the map"
            assert rep["removed"].get("lexical", 0) >= 1, rep
        finally:
            hc.close()


def test_existing_memories_get_entity_links():
    with tempfile.TemporaryDirectory() as tmp:
        hc = _seed(tmp)
        try:
            t1 = "Customer churn reports come from the dashboard named Atlas."
            t2 = "Atlas is refreshed every Monday at 06:00."
            a = hc.store.add(t1, encode_text(t1), 1.0, 0.6, 0.6)   # written before
            b = hc.store.add(t2, encode_text(t2), 1.0, 0.6, 0.6)   # entity links existed
            rep = hc.relink(dry_run=False)
            ent = [e for e in _links(hc, "entity") if {e["src"], e["dst"]} == {a, b}]
            assert ent, rep
            assert rep["added_entity"] >= 1, rep
        finally:
            hc.close()


def test_relink_is_idempotent():
    # Seen on the real memory: a second dry run still "added" 100+ entity links
    # per context, for pairs already joined by a lexical link, and each --apply
    # would have reinforced those weights again.
    with tempfile.TemporaryDirectory() as tmp:
        hc = _seed(tmp)
        try:
            ids = [hc.store.add(t, encode_text(t), 1.0, 0.6, 0.6) for t in (
                "The dashboard named Atlas is refreshed every Monday at 06:00.",
                "The dashboard named Atlas is refreshed every Monday at 07:00.")]
            hc.store.link(ids[0], ids[1], weight=0.9, type="lexical")  # strong, survives
            hc.relink(dry_run=False)
            w1 = sorted((e["src"], e["dst"], e["weight"]) for e in _links(hc))
            rep = hc.relink(dry_run=False)
            w2 = sorted((e["src"], e["dst"], e["weight"]) for e in _links(hc))
            assert rep["added_entity"] == 0 and not rep["removed"], rep
            assert w1 == w2, "a second relink changed the graph"
        finally:
            hc.close()


def test_new_writes_link_above_the_measured_threshold():
    # Otherwise every new memory would weave noise-level links again.
    with tempfile.TemporaryDirectory() as tmp:
        hc = _seed(tmp)
        try:
            hc.store.set_meta("link_threshold", "0.99")
            hc.remember("the deploy work item was reviewed again today", 0.6)
            new = max(r["id"] for r in hc.store.all(only_active=False))
            lex = [e for e in _links(hc, "lexical") if new in (e["src"], e["dst"])]
            assert not lex, f"linked below the stored threshold: {lex}"
        finally:
            hc.close()


if __name__ == "__main__":
    raise SystemExit(run_tests(globals()))
