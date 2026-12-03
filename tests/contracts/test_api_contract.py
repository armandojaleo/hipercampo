"""
El CONTRATO de la API — congelado de cara a la beta.

Si este test falla, no es un bug del test: es que se ha roto compatibilidad.
Cambiar un nombre, quitar un parámetro o alterar la forma de una respuesta exige
una decisión consciente (y una entrada en el CHANGELOG), no un despiste.

Ejecuta:  python tests/test_api_contract.py
"""

import atexit
import inspect
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/

from helpers import run_tests, clean, memory      # noqa: E402

# El contrato del servidor nunca debe abrir la memoria real del desarrollador.
_SERVER_DB = Path("data/_t_api_server.db")
os.environ["HIPERCAMPO_DB"] = str(_SERVER_DB)
os.environ["HIPERCAMPO_NAMESPACE"] = "test-api-contract"


def _cerrar_server_de_prueba():
    server = sys.modules.get("hipercampo.server")
    if server is not None:
        server.hc.close()
    for suffix in ("", "-wal", "-shm"):
        Path(str(_SERVER_DB) + suffix).unlink(missing_ok=True)


atexit.register(_cerrar_server_de_prueba)

# herramienta -> parámetros (nombre: ¿tiene valor por defecto?)
HERRAMIENTAS = {
    "hc_remember":      {"text": False, "importance": True, "confidence": True},
    # `ids` es DELIBERADO: el hook inyecta un índice (#id por línea) y así se
    # lee el detalle. Por eso `query` pasa a tener valor por defecto.
    "hc_recall":        {"query": True, "k": True, "include_history": True,
                         "max_scan": True, "nav": True, "nav_auto": True,
                         "ids": True},
    "hc_update":        {"target": True, "new_text": True, "importance": True,
                         "memory_id": True, "confidence": True},
    "hc_remember_fact": {"subject": True, "predicate": True, "object": True,
                         "time": True, "source": True},
    "hc_ask_role":      {"role": False, "subject": True, "predicate": True,
                         "object": True, "time": True, "source": True,
                         "days_ago": True},
    "hc_muse":          {"query": False, "k": True},
    "hc_dream":         {"max_bridges": True, "dry_run": True},
    "hc_accept_bridge": {"a_id": False, "b_id": False},
    "hc_reject_bridge": {"a_id": False, "b_id": False},
    "hc_assist":        {"message": False, "k": True, "max_scan": True,
                         "nav": True, "nav_auto": True},
    "hc_sleep":         {},
    "hc_consolidate":   {},
    "hc_forget":        {"dry_run": True},
    # `tipo` -> `kind` al pasar la superficie pública a inglés. Es un cambio de
    # firma DELIBERADO, y este test lo cazó: por eso se toca aquí a mano y no se
    # relaja la comprobación. `Hipercampo.learn()` sigue aceptando `tipo=` y los
    # valores en español, así que quien ya llamaba a la API de Python no se rompe;
    # lo que cambia es el nombre que ve el LLM en la herramienta MCP.
    "hc_learn":         {"text": False, "kind": True},
    "hc_reflex":        {"lesson_id": False, "trigger": False, "example": False,
                         "where": True},
    "hc_identity":      {"k": True},
    "hc_unlearn":       {"memory_id": False},
    "hc_health":        {"full": True},
    "hc_stats":         {},
    # Añadida, no sustituye a nada: la puerta a las herramientas que ya no se
    # anuncian de entrada para no gastar tokens en cada petición. Las 18 de arriba
    # siguen existiendo con la misma firma; lo que cambia es CUÁNDO se anuncian.
    "hc_tools":         {"name": True, "args": True},
    # Added, replace nothing: the hypothesis log (cycle/hypotheses.py). On demand
    # through hc_tools, so they add no tokens to every request.
    "hc_predict":       {"claim": False, "because": True, "confidence": True},
    "hc_outcome":       {"prediction_id": False, "result": False, "what_happened": True},
}


def _tools():
    import hipercampo.server as server
    return {n: f for n, f in vars(server).items() if n.startswith("hc_")}


def test_all_tools_present_with_no_extras():
    vivas = set(_tools())
    assert vivas == set(HERRAMIENTAS), (
        f"faltan: {set(HERRAMIENTAS) - vivas} · sobran: {vivas - set(HERRAMIENTAS)}")


def test_parameters_do_not_change_accidentally():
    for nombre, fn in _tools().items():
        firma = inspect.signature(fn)
        params = {p.name: (p.default is not inspect.Parameter.empty)
                  for p in firma.parameters.values()}
        assert params == HERRAMIENTAS[nombre], (
            f"{nombre}: la firma cambió\n  contrato: {HERRAMIENTAS[nombre]}"
            f"\n  código:   {params}")


def test_todas_documentadas():
    for nombre, fn in _tools().items():
        assert fn.__doc__ and len(fn.__doc__.strip()) > 40, f"{nombre} sin docstring útil"


# --- formas de respuesta (las claves que un cliente puede asumir) -----------

def test_remember_shape():
    hc = memory("api_rem")
    r = hc.remember("un dato totalmente nuevo para el contrato", 0.6)
    assert {"stored", "id", "novelty", "surprise", "importance"} <= set(r), r



def test_hc_recall_mcp_exposes_nav_budget_and_passes_it_to_core():
    import hipercampo.server as server

    class FakeHC:
        def __init__(self):
            self.calls = []

        def recall(self, query, k=5, include_history=False, max_scan=None, nav=False,
                   on_abstain="empty"):
            self.calls.append({
                "query": query,
                "k": k,
                "include_history": include_history,
                "max_scan": max_scan,
                "nav": nav,
            })
            return [{"id": 1, "text": "ok"}]

    viejo = server.hc
    fake = FakeHC()
    server.hc = fake
    try:
        r = server.hc_recall("consulta", k=99, include_history=True, max_scan=0,
                             nav=True)
    finally:
        server.hc = viejo

    assert r == [{"id": 1, "text": "ok"}]
    assert fake.calls == [{
        "query": "consulta",
        "k": 50,
        "include_history": True,
        "max_scan": 1,
        "nav": True,
    }]
    fake.calls.clear()
    server.hc = fake
    try:
        server.hc_recall("consulta", nav=True, nav_auto=True)
    finally:
        server.hc = viejo
    assert fake.calls[-1]["nav"] == "auto"


def test_recall_shape():
    hc = memory("api_rec")
    hc.remember("el faro de alejandria guiaba a los barcos de noche", 0.7)
    hits = hc.recall("faro que guiaba a los barcos")
    assert hits, "debió recordar"
    assert {"id", "text", "kind", "score", "activation",
            "strength", "confidence", "utility"} <= set(hits[0]), hits[0]



def test_hc_assist_mcp_exposes_nav_budget_and_passes_it_to_core():
    import hipercampo.server as server

    class FakeHC:
        def __init__(self):
            self.calls = []

        def assist(self, message, k=3, max_scan=None, nav=False):
            self.calls.append({
                "message": message,
                "k": k,
                "max_scan": max_scan,
                "nav": nav,
            })
            return {"action": "nothing"}

    viejo = server.hc
    fake = FakeHC()
    server.hc = fake
    try:
        r = server.hc_assist("turno", k=99, max_scan=0, nav_auto=True)
    finally:
        server.hc = viejo

    assert r == {"action": "nothing"}
    assert fake.calls == [{
        "message": "turno",
        "k": 50,
        "max_scan": 1,
        "nav": "auto",
    }]
def test_stats_and_health_shape():
    hc = memory("api_st")
    s = hc.stats()
    assert {"active_episodic", "semantic", "archived", "dormant",
            "total", "total_physical", "db", "graph", "identity"} <= set(s), s
    assert {"links", "knn", "dream_pending", "knn_coverage"} <= set(s["graph"]), s
    assert {"items", "active"} <= set(s["identity"]), s
    h = hc.health()
    assert {"db", "namespace", "integrity", "schema", "readable",
            "writable", "healthy"} <= set(h), h


def test_resilient_error_shape():
    hc = memory("api_err")
    hc.store.db.close()
    hc.store.path = "Z:/no/existe.db"
    r = hc.recall("lo que sea")
    assert {"error", "suggestion"} <= set(r), r
    hc.store.path = ""


if __name__ == "__main__":
    clean()
    sys.exit(run_tests(dict(globals())))
