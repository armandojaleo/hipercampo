"""
Linked contexts are READ, never written. An adversarial review showed three
ways a project that only reads another one wrote into it:

  - links are keyed by (src, dst) across every context, and the upsert updated
    whichever row held the pair, so A's writes reweighted B's associations;
  - A's dream proposed bridges between B's memories, as A-owned rows that then
    blocked B's own proposals (B's accept_bridge always failed);
  - A's remember of a text B already had was vetoed as redundant: A stored
    nothing of its own and "reinforced" B's id instead.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/
from helpers import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT))
from hipercampo.cycle.memory import Hipercampo  # noqa: E402

_FACTS = [
    "The billing service runs on host kestrel01 behind nginx",
    "The billing service writes invoices to the ledger database",
    "The ledger database is backed up nightly to bucket ledger-bak",
    "Nginx terminates TLS with certificates from the internal CA",
    "The internal CA rotates certificates every ninety days",
    "Host kestrel01 is patched on the first Monday of each month",
    "Invoices are emailed to customers by the mailer worker",
    "The mailer worker retries failed emails three times",
    "Bucket ledger-bak has object lock enabled for compliance",
    "Monthly patching on kestrel01 requires a billing maintenance window",
    "The billing maintenance window is announced in the status page",
    "Certificates from the internal CA are monitored by the TLS exporter",
]


def _b_state(db):
    mem = db.execute("SELECT * FROM memories WHERE namespace='projB' ORDER BY id").fetchall()
    links = db.execute("SELECT * FROM links WHERE namespace='projB' "
                       "ORDER BY src, dst").fetchall()
    return [tuple(r) for r in mem], [tuple(r) for r in links]


def test_a_reader_never_writes_into_what_it_reads(tmp_path):
    path = str(tmp_path / "l.db")
    b = Hipercampo(path, namespace="projB")
    for f in _FACTS:
        b.remember(f)
    b.close()

    a = Hipercampo(path, namespace="projA", linked=["projB"])
    before = _b_state(a.store.db)
    owned = a.store.db.execute("SELECT src, dst FROM links WHERE namespace='projB' "
                               "AND type <> 'knn' LIMIT 1").fetchone()
    assert owned, "B has no links: the upsert half of this test would prove nothing"
    a.store.link(owned[0], owned[1], 0.9)                 # a pair B already owns
    a.dream(max_bridges=5, dry_run=False)
    mine = a.remember(_FACTS[2], importance=0.6)
    for f in _FACTS[:6]:                                   # atomize/link against B's rows
        a.remember(f + " (seen from project A)")
    after = _b_state(a.store.db)
    foreign_dreams = a.store.db.execute(
        "SELECT COUNT(*) FROM links l JOIN memories s ON s.id=l.src "
        "JOIN memories d ON d.id=l.dst WHERE l.namespace='projA' AND l.type='dream' "
        "AND s.namespace='projB' AND d.namespace='projB'").fetchone()[0]
    a.close()

    assert after == before, "project A changed project B's memories or links"
    assert foreign_dreams == 0, "A proposed bridges between B's memories"
    assert mine.get("stored") is True, f"A kept nothing of its own: {mine}"
