"""
Tests de los CUATRO EJES separados (novedad/importancia/fiabilidad/utilidad).
Cada eje debe tener un efecto DISTINTO y comprobable. Ejecuta:
    python tests/test_axes.py
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/

from hipercampo.cycle.memory import Hipercampo             # noqa: E402

_DB = "data/_test_axes.db"
_cur = None


def fresh():
    global _cur
    if _cur is not None:
        _cur.close()
    try:
        Path(_DB).unlink(missing_ok=True)
    except PermissionError:
        pass
    _cur = Hipercampo(_DB)
    return _cur


def _envejecer(hc, dias):
    hc.store.db.execute("UPDATE memories SET last_access = ?", (time.time() - dias * 86400,))
    hc.store.commit()


# FIABILIDAD afecta al RANKING de recuperación --------------------------------
def test_confidence_improves_ranking():
    hc = fresh()
    r = hc.remember("el número de soporte es el 900 123 456", importance=0.5,
                    confidence=0.2)
    mid = r["id"]
    antes = hc.recall("cuál es el número de soporte", k=1)[0]["score"]
    hc.store.db.execute("UPDATE memories SET confidence = 0.95 WHERE id = ?", (mid,))
    hc.store.commit()
    despues = hc.recall("cuál es el número de soporte", k=1)[0]["score"]
    assert despues > antes, f"más fiabilidad debería subir el score: {antes} -> {despues}"


# UTILIDAD (uso real) protege del OLVIDO --------------------------------------
def test_utility_protects_from_forgetting():
    hc = fresh()
    a = hc.remember("nota trivial: la sala grande es la B", importance=0.2)["id"]
    b = hc.remember("nota trivial: la sala pequeña es la C", importance=0.2)["id"]
    # 'a' se ha usado mucho (alta utilidad); 'b' nunca
    hc.store.db.execute("UPDATE memories SET access_count = 9 WHERE id = ?", (a,))
    hc.store.commit()
    _envejecer(hc, 90)                                  # las dos, viejas
    hc.forget(dry_run=False)
    vivos = {r["id"] for r in hc.store.all(only_active=False)}
    assert a in vivos, "lo MUY usado no debería olvidarse aunque sea trivial"
    assert b not in vivos, "lo trivial y nunca usado sí debería olvidarse"


# IMPORTANCIA protege del OLVIDO (independiente del uso) -----------------------
def test_importance_protects_even_without_use():
    hc = fresh()
    imp = hc.remember("dato crítico: el disyuntor general está en el sótano", 0.9)["id"]
    triv = hc.remember("dato trivial: hoy hubo niebla", 0.2)["id"]
    _envejecer(hc, 120)
    hc.forget(dry_run=False)
    vivos = {r["id"] for r in hc.store.all(only_active=False)}
    assert imp in vivos and triv not in vivos


# Un DRY RUN no toca nada ------------------------------------------------------
def test_forget_dry_run_forgets_nothing():
    """hc_forget defaults to dry_run=True as the safe report. It still called
    mark_dormant: the report put the memories it listed to sleep."""
    hc = fresh()
    triv = hc.remember("dato trivial: hoy hubo niebla", 0.2)["id"]
    _envejecer(hc, 120)
    rep = hc.forget(dry_run=True)
    assert triv in rep["ids"], rep
    row = hc.store.db.execute("SELECT dormant FROM memories WHERE id=?", (triv,)).fetchone()
    assert row[0] == 0, "a dry run put a memory to sleep"


# El olvido no se COMPONE al repetirse ----------------------------------------
def test_forgetting_does_not_compound_across_runs():
    """Each run decayed the ALREADY-decayed strength by the full age since
    last_access, so three back-to-back runs forgot a 14-day-old memory the
    documented curve keeps for weeks. Running sleep more often must not make
    the memory forget faster."""
    hc = fresh()
    mid = hc.remember("nota: el aparcamiento cierra a las diez", 0.2)["id"]
    _envejecer(hc, 14)
    hc.forget(dry_run=False)
    first = hc.store.db.execute("SELECT strength FROM memories WHERE id=?", (mid,)).fetchone()[0]
    for _ in range(4):
        hc.forget(dry_run=False)
    row = hc.store.db.execute("SELECT strength, dormant FROM memories WHERE id=?",
                              (mid,)).fetchone()
    assert row[1] == 0, "forgotten by repetition, not by time"
    assert abs(row[0] - first) < 0.01, f"strength kept falling: {first} -> {row[0]}"


# Los ejes se EXPONEN en el recall --------------------------------------------
def test_recall_exposes_axes():
    hc = fresh()
    hc.remember("el wifi de invitados es abierto", importance=0.4, confidence=0.9)
    h = hc.recall("wifi de invitados", k=1)[0]
    assert "confidence" in h and "utility" in h and "strength" in h


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            try:
                fn(); print(f"ok   {name}")
            except AssertionError as e:
                fails += 1; print(f"FAIL {name}: {e}")
    if _cur is not None:
        _cur.close()
    try:
        Path(_DB).unlink(missing_ok=True)
    except PermissionError:
        pass
    print(f"\n{'OK' if not fails else f'{fails} FALLARON'}")
    sys.exit(1 if fails else 0)
