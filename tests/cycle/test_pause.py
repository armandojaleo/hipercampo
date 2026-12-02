"""
Pause is 'do not record': no new memories, no reinforcement, no maintenance.

`remember` honoured it from the start. An adversarial review found every other
writer did not: `update` superseded and stored, `get` reinforced, `muse` woke
dormant memories, and `sleep` created a semantic memory, all while paused.
"""

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/
from helpers import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT))
from hipercampo.cycle.memory import Hipercampo  # noqa: E402


def _snapshot(hc) -> list:
    return hc.store.db.execute(
        "SELECT id, text, strength, access_count, dormant, superseded, consolidated "
        "FROM memories ORDER BY id").fetchall()


def _seed(tmp_path) -> Hipercampo:
    hc = Hipercampo(str(tmp_path / "p.db"), namespace="proj")
    hc.remember("el servidor de builds es kestrel01 en el rack dos", 0.5)
    hc.remember("el servidor de builds kestrel01 tiene 64 GB de ram", 0.5)
    hc.remember("la cafetera de la tercera planta esta rota", 0.2)
    hc.store.db.execute("UPDATE memories SET dormant=1, last_access=? WHERE id=3",
                        (time.time() - 90 * 86400,))
    hc.store.commit()
    return hc


def test_nothing_writes_while_paused(tmp_path):
    hc = _seed(tmp_path)
    before = [tuple(r) for r in _snapshot(hc)]
    os.environ["HIPERCAMPO_PAUSED"] = "1"
    try:
        up = hc.update("servidor de builds", "el servidor de builds es osprey02")
        hc.get([1, 2])
        hc.muse("cafetera rota de la planta")
        hc.sleep()
        hc.consolidate()
        hc.forget(dry_run=False)
        hc.dream(dry_run=False)
    finally:
        del os.environ["HIPERCAMPO_PAUSED"]
    after = [tuple(r) for r in _snapshot(hc)]
    hc.close()
    assert up.get("paused") is True, up
    assert after == before, f"paused, yet the memory changed:\n{before}\n{after}"
