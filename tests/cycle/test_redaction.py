"""
With HIPERCAMPO_REDACT_SECRETS=1, a secret is masked on EVERY write path.

Only `remember` masked. `update` stored the plaintext and superseded the
redacted copy, so the secret became the live one; `learn` wrote it to
`__self__`, which every project reads; `remember_fact` wrote it twice, in the
text shadow and in facts.fields.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/
from helpers import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT))
from hipercampo.cycle import memory as mem  # noqa: E402

_TOKEN = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2"


def _dump(hc) -> str:
    db = hc.store.db
    rows = [r[0] for r in db.execute("SELECT text FROM memories")]
    rows += [r[0] for r in db.execute("SELECT fields FROM facts")]
    return json.dumps(rows)


def test_every_write_path_masks(tmp_path, monkeypatch):
    monkeypatch.setattr(mem, "REDACT_SECRETS", True)
    hc = mem.Hipercampo(str(tmp_path / "r.db"), namespace="proj")
    try:
        hc.remember(f"the deploy bot token is {_TOKEN} for now", 0.5)
        hc.update("deploy bot token", f"the deploy bot token rotated to {_TOKEN}x9")
        hc.learn(f"never paste {_TOKEN} into a commit message", "rule")
        hc.remember_fact({"subject": "deploy bot", "predicate": "uses token",
                          "object": _TOKEN})
        dumped = _dump(hc)
    finally:
        hc.close()
    assert _TOKEN not in dumped, dumped
