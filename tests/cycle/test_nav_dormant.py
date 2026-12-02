"""
Forgetting holds on every retrieval path, the navigable graph included.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/
from helpers import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT))
from hipercampo.cycle.memory import Hipercampo  # noqa: E402


def test_nav_recall_does_not_return_forgotten_memories(tmp_path):
    """Scan recall skips dormant memories; the navigable-graph path fetched
    whatever the graph returned and only dropped consolidated/superseded, so
    a forgotten memory came back first, and was reinforced."""
    hc = Hipercampo(str(tmp_path / "n.db"), namespace="proj")
    facts = ["The billing service runs on host kestrel01 behind nginx",
             "The ledger database is backed up nightly to bucket ledger-bak",
             "The internal CA rotates certificates every ninety days",
             "Invoices are emailed to customers by the mailer worker",
             "The mailer worker retries failed emails three times",
             "Deploys to production happen on Thursdays after the standup",
             "The secret santa budget this year is forty euros per person",
             "Bucket ledger-bak has object lock enabled for compliance"]
    ids = [hc.remember(f)["id"] for f in facts]
    gone = ids[6]
    hc.store.mark_dormant([gone])
    hits = hc.recall("what is the secret santa budget this year", nav=True,
                     on_abstain="candidates")
    row = hc.store.db.execute("SELECT access_count FROM memories WHERE id=?",
                              (gone,)).fetchone()
    hc.close()
    assert gone not in [h["id"] for h in hits], hits
    assert row[0] == 0, "a forgotten memory was reinforced"
