"""
Argumentos límite que llegan desde fuera (MCP, CLI, API): un id fuera del rango de
SQLite, un k NaN o infinito, un k negativo. Ninguno debe reventar: un id imposible
es un id que no existe, y un k absurdo se acota.

Ejecuta:  python tests/cycle/test_edge_args.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/

import helpers  # noqa: E402,F401
from hipercampo.cycle.memory import Hipercampo             # noqa: E402

_DB = "data/_test_edge_args.db"


def _hc():
    Path(_DB).unlink(missing_ok=True)
    hc = Hipercampo(_DB)
    hc.remember("el servidor de producción está alojado en Frankfurt", 0.7)
    return hc


def test_an_id_beyond_sqlite_is_simply_absent():
    """get([10**30]) raised OverflowError: Python int too large to convert to
    SQLite INTEGER, and the MCP tool answered with a crash."""
    hc = _hc()
    try:
        assert hc.get([10**30, -(10**30), "x"]) == []
        assert [m["id"] for m in hc.get([10**30, 1])] == [1]
        r = hc.update("", "el servidor de producción está en Madrid", memory_id=10**30)
        assert not r.get("updated"), r
    finally:
        hc.close()


def test_k_that_is_not_a_number_is_bounded():
    hc = _hc()
    try:
        for k in (float("nan"), float("inf"), -float("inf"), 10**30, -5):
            hits = hc.recall("servidor de producción", k=k, on_abstain="candidates")
            assert isinstance(hits, list) and len(hits) <= 100, k
    finally:
        hc.close()


def test_muse_with_negative_k_does_not_silently_drop_seeds():
    """[:k] with k=-1 dropped the best seed's companions instead of bounding."""
    hc = _hc()
    try:
        assert hc.muse("servidor de producción", k=-1) == \
            hc.muse("servidor de producción", k=1)
        hc.muse("servidor de producción", k=float("nan"), hops=10**30)
    finally:
        hc.close()


if __name__ == "__main__":
    for nombre, fn in sorted(globals().items()):
        if nombre.startswith("test_"):
            fn()
            print("OK", nombre)
