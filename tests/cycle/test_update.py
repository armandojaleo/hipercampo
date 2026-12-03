"""
Tests de ACTUALIZACIÓN de hechos (supersesión) — la grieta de las contradicciones.
Ejecuta:  python tests/test_update.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/

from hipercampo.cycle import memory                         # noqa: E402
from hipercampo.cycle.memory import Hipercampo             # noqa: E402

_DB = "data/_test_update.db"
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


def test_update_replaces_old_fact():
    hc = fresh()
    hc.remember("el servidor de producción está alojado en Frankfurt", 0.7)
    r = hc.update("dónde está alojado el servidor de producción",
                  "el servidor de producción está alojado en Dublín")
    assert r["updated"] and r["superseded_id"] is not None
    # el recall debe devolver Dublín por encima de Frankfurt
    hits = hc.recall("¿dónde está el servidor de producción?", k=3)
    assert hits and "Dublín" in hits[0]["text"], f"esperaba Dublín primero: {hits[0]['text']}"


def test_lo_superado_queda_pero_demovido():
    hc = fresh()
    hc.remember("el certificado ssl caduca el quince de diciembre", 0.7)
    hc.update("cuándo caduca el certificado ssl",
              "el certificado ssl caduca el treinta de marzo")
    textos = [r["text"] for r in hc.store.all(only_active=False)]
    # ambas versiones existen (historia), pero la vieja está marcada superada
    assert any("diciembre" in t for t in textos)
    assert any("marzo" in t for t in textos)
    viejo = [r for r in hc.store.all(only_active=False) if "diciembre" in r["text"]][0]
    assert viejo["superseded"] == 1


def test_remember_warns_about_possible_update():
    hc = fresh()
    hc.remember("Armando prefiere respuestas honestas y directas", 0.8)
    r = hc.remember("Armando prefiere respuestas honestas y directas y breves", 0.8)
    # muy parecido -> debe incluir el aviso para que el LLM decida usar hc_update
    assert "similar_to" in r, "debería avisar de un recuerdo parecido"


def test_distinct_facts_do_not_overwrite_each_other():
    hc = fresh()
    hc.remember("el servidor de producción está en Frankfurt", 0.7)
    r = hc.remember("el servidor de pruebas se reinicia los domingos", 0.7)
    # son distintos: el segundo se guarda normal y NO marca supersesión ni aviso fuerte
    assert r["stored"] is True
    assert "similar_to" not in r


def test_sleep_does_not_resurrect_a_replaced_fact():
    """consolidate grouped superseded episodes with the rest: the old host and
    the new one merged into one LIVE semantic memory, and recall answered
    with the replaced value again."""
    hc = fresh()
    hc.remember("The staging database lives on host kestrel01 in rack 4")
    hc.remember("Deploys to production happen on Thursdays after the standup")
    u = hc.update("staging database host",
                  "The staging database lives on host osprey02 in rack 4")
    assert u.get("updated"), u
    hc.consolidate()
    live = [r["text"] for r in hc.store.all(only_active=True)
            if not r["superseded"]]
    assert not any("kestrel01" in t for t in live), live


def _live(hc) -> list:
    return [r["text"] for r in hc.store.all(only_active=True) if not r["superseded"]]


def _grouped(hc):
    """A group holding two DIFFERENT facts. Consolidation stopped making these on
    2026-12-03 (it only folds restatements now), but every memory written before
    keeps them: the real one had 105. So the group is built the old way, on
    purpose, and update must still handle it."""
    hc.remember("The staging database lives on host kestrel01 in rack 4")
    hc.remember("The staging database backups run on host kestrel01 every night")
    hc.remember("Deploys to production happen on Thursdays after the standup")
    rule = memory._same_subject_rule
    memory._same_subject_rule = lambda rows: (lambda i, j: True)
    try:
        hc.consolidate()
    finally:
        memory._same_subject_rule = rule
    groups = [r for r in hc.store.all(only_active=True) if r["kind"] == "semantic"]
    assert groups, "the setup must produce a group, or this test proves nothing"
    return groups[0]


def test_updating_a_grouped_fact_keeps_the_rest_of_the_group():
    """Updating by the id recall showed (the group) superseded the WHOLE group:
    the unrelated backups fact vanished from recall."""
    hc = fresh()
    group = _grouped(hc)
    u = hc.update("", "The staging database now lives on host osprey02 in rack 9",
                  memory_id=group["id"])
    assert u.get("updated"), u
    live = " | ".join(_live(hc))
    assert "backups run on host kestrel01 every night" in live, live
    assert "lives on host kestrel01" not in live, live
    assert "osprey02" in live, live


def test_updating_an_archived_fact_does_not_leave_the_group_asserting_it():
    """The match fell on the archived episode: update reported success while
    the live group kept saying the old host."""
    hc = fresh()
    _grouped(hc)
    u = hc.update("staging database lives on host kestrel01",
                  "The staging database now lives on host osprey02 in rack 9")
    assert u.get("updated"), u
    live = " | ".join(_live(hc))
    assert "lives on host kestrel01" not in live, live
    assert "backups run on host kestrel01 every night" in live, live


def test_restating_a_superseded_fact_is_stored_again():
    """The superseded row still counted for redundancy: saying the old fact again
    (Dublin back to Frankfurt) was 'redundant', nothing was stored, and the
    retired row got reinforced instead."""
    hc = fresh()
    hc.remember("el servidor de producción está alojado en Frankfurt", 0.7)
    hc.update("dónde está alojado el servidor de producción",
              "el servidor de producción está alojado en Dublín")
    r = hc.remember("el servidor de producción está alojado en Frankfurt", 0.7)
    assert r["stored"], r
    live = [m["text"] for m in hc.store.all() if not m["superseded"]]
    assert any("Frankfurt" in t for t in live), live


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
