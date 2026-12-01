"""
Tests del olvido que NO borra (latente) y del recuerdo inspirador (muse).
Ejecuta:  python tests/test_muse.py
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/

from hipercampo.cycle.memory import Hipercampo             # noqa: E402

_DB = "data/_test_muse.db"
_cur = None


def _open(ns="m"):
    global _cur
    if _cur is not None:
        _cur.close()
    _clean()
    _cur = Hipercampo(_DB, namespace=ns)
    return _cur


def _clean():
    global _cur
    if _cur is not None:
        _cur.close(); _cur = None
    for suf in ("", "-wal", "-shm"):
        try:
            Path(_DB + suf).unlink(missing_ok=True)
        except PermissionError:
            pass


def _envejecer(hc, dias):
    hc.store.db.execute("UPDATE memories SET last_access = ?", (time.time() - dias * 86400,))
    hc.store.commit()


# --- el olvido ADORMECE, no borra -------------------------------------------
def test_forgetting_makes_dormant_instead_of_deleting():
    hc = _open()
    mid = hc.remember("una idea trivial que quedará latente con el tiempo", 0.2)["id"]
    _envejecer(hc, 90)
    hc.forget(dry_run=False)
    # fuera de la memoria viva...
    assert hc.stats()["total"] == 0
    assert hc.stats()["dormant"] >= 1
    # ...pero el recuerdo SIGUE existiendo (latente), no se borró
    assert hc.store.get(mid) is not None
    assert hc.store.get(mid)["dormant"] == 1
    _clean()


def test_normal_recall_does_not_see_dormant_memories():
    hc = _open()
    hc.remember("nota latente sobre mariposas azules del amazonas", 0.2)
    _envejecer(hc, 90)
    hc.forget(dry_run=False)
    assert hc.recall("mariposas azules del amazonas", k=5) == []
    _clean()


# --- muse trae conexiones indirectas y resucita lo latente ------------------
def test_muse_revives_dormant_memory():
    hc = _open()
    # dos recuerdos asociados por vocabulario compartido
    hc.remember("el río amazonas alberga mariposas azules enormes", 0.6)
    viejo = hc.remember("las mariposas azules inspiraron un cuadro famoso", 0.2)["id"]
    # adormecemos solo el segundo (simulamos que el tiempo lo sepultó)
    hc.store.mark_dormant([viejo])
    # muse sobre el primero debería tirar del hilo asociativo y despertar al segundo
    ideas = hc.muse("mariposas azules del amazonas", k=3)
    resucito = hc.store.get(viejo)["dormant"] == 0
    assert resucito or any(h.get("resurfaced") for h in ideas), \
        f"muse debería resucitar el recuerdo latente asociado: {ideas}"
    _clean()


_UNRELATED = [
    "We deploy the API to Fly.io in the Frankfurt region.",
    "The mobile app is written in Flutter so one team ships both iOS and Android.",
    "Background jobs run on Celery with Redis as the broker.",
    "The design system uses Inter for text and a 4-pixel spacing grid.",
    "Invoices are generated as PDFs with WeasyPrint from HTML templates.",
    "Logs are kept 30 days in Loki, then deleted for GDPR reasons.",
    "The weekly release goes out on Tuesdays after the QA sign-off.",
    "Search is served by Meilisearch, reindexed by a worker after each write.",
    "Translations are managed in Weblate by volunteers.",
    "The public status page is hosted on Instatus, separate from our infra.",
]


def test_knn_map_links_are_not_associations():
    # knn links are the navigation MAP: every write links its 4 nearest, even
    # at noise-level similarity. Treating them as associations made muse offer
    # "indirect connections" between unrelated facts (Flutter -> Celery) and
    # wake dormant memories through them. Measured 2026-12-01.
    hc = _open()
    for t in _UNRELATED:
        hc.remember(t, 0.6)
    knn = [e for e in hc.store.links_dump(include_proposed=False) if e["type"] == "knn"]
    assert knn, "precondition: the map exists"
    for e in knn:
        assert e["dst"] not in dict(hc.store.neighbors(e["src"])) or any(
            o["type"] != "knn" for o in hc.store.links_dump(include_proposed=False)
            if {o["src"], o["dst"]} == {e["src"], e["dst"]}), e
    _clean()


def test_muse_offers_no_indirect_link_between_unrelated_facts():
    hc = _open()
    for t in _UNRELATED:
        hc.remember(t, 0.6)
    ideas = hc.muse("The mobile app is written in Flutter so one team ships both "
                    "iOS and Android.", k=3)
    assert not [i for i in ideas if i["via"] == "indirect association"], ideas
    _clean()


def test_a_shared_rare_name_links_two_memories_and_muse_follows_it():
    # Two short facts that share only a proper name stayed unlinked (the
    # similarity threshold is high for short sentences), so muse's indirect
    # path did not exist: 50 project facts formed 2 links. A shared entity
    # (capitalised mid-sentence, or an identifier) now links them.
    hc = _open()
    for t in _UNRELATED:
        hc.remember(t, 0.6)
    a = hc.remember("Customer churn reports come from the dashboard named Atlas.", 0.6)["id"]
    b = hc.remember("Atlas is refreshed every Monday at 06:00.", 0.6)["id"]
    links = [e for e in hc.store.links_dump(include_proposed=False)
             if {e["src"], e["dst"]} == {a, b} and e["type"] != "knn"]
    assert [e for e in links if e["type"] == "entity"], links
    ideas = hc.muse("how fresh are the churn reports?", k=3)
    assert any("Monday" in i["text"] for i in ideas), ideas
    _clean()


def test_a_capital_after_a_list_bullet_is_a_sentence_start():
    # Seen on a real memory: "[grouped x2] - Aplicado también..." made
    # "aplicado" an entity, because "- " was not read as a sentence start.
    from hipercampo.core.entities import entities
    for t in ("[grouped x2] - Aplicado también a los nodos",
              "· No push/tag performed.", "• Measured on CI", "* Edit failed",
              "1) Review the plan"):
        assert not entities(t) - {"x2", "ci"}, (t, entities(t))   # CI is a real one
    assert entities("- the commit a8d42a4 was pushed") == {"a8d42a4"}


def test_common_words_do_not_make_entity_links():
    hc = _open()
    hc.remember("The billing service sends a report every day.", 0.6)
    hc.remember("The search service keeps a small cache in memory.", 0.6)
    ents = [e for e in hc.store.links_dump(include_proposed=False)
            if e["type"] == "entity"]
    assert not ents, ents
    _clean()


def test_muse_with_empty_query():
    hc = _open()
    hc.remember("algo cualquiera", 0.5)
    assert hc.muse("", k=3) == []
    _clean()


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            try:
                fn(); print(f"ok   {name}")
            except AssertionError as e:
                fails += 1; print(f"FAIL {name}: {e}")
            except Exception as e:
                fails += 1; print(f"ERROR {name}: {e}")
    _clean()
    print(f"\n{'OK' if not fails else f'{fails} FALLARON'}")
    sys.exit(1 if fails else 0)
