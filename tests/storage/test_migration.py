"""
Test de MIGRACIÓN desde esquemas antiguos. Blinda la regresión que tumbó el
servidor: los índices se creaban ANTES de añadir las columnas que indexan
("no such column: namespace") al abrir una base de datos vieja.
Ejecuta:  python tests/test_migration.py
"""

import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/

from hipercampo.cycle.memory import Hipercampo             # noqa: E402

_DB = "data/_test_migr.db"


def _clean():
    for suf in ("", "-wal", "-shm"):
        Path(_DB + suf).unlink(missing_ok=True)
    for bak in Path(_DB).parent.glob(Path(_DB).name + ".bak-v*"):
        bak.unlink(missing_ok=True)


def _crear_bd_v0():
    """Esquema ORIGINAL (v0): sin namespace, confidence, superseded, dormant, fact_id."""
    _clean()
    db = sqlite3.connect(_DB)
    db.executescript("""
        CREATE TABLE memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT 'episodic', hv BLOB NOT NULL,
            novelty REAL NOT NULL DEFAULT 1.0, importance REAL NOT NULL DEFAULT 0.5,
            strength REAL NOT NULL DEFAULT 1.0, access_count INTEGER NOT NULL DEFAULT 0,
            created REAL NOT NULL, last_access REAL NOT NULL,
            consolidated INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE links (src INTEGER NOT NULL, dst INTEGER NOT NULL,
            weight REAL NOT NULL DEFAULT 1.0, PRIMARY KEY (src, dst));
    """)
    now = time.time()
    db.execute("INSERT INTO memories(text,hv,created,last_access) VALUES(?,?,?,?)",
               ("un recuerdo de la version antigua", b"\x00" * 1250, now, now))
    db.commit(); db.close()


def test_opens_old_database_without_breaking():
    _crear_bd_v0()
    hc = Hipercampo(_DB, namespace="proyecto")      # antes: OperationalError
    assert hc.stats()["total"] >= 0
    hc.close(); _clean()


def test_migrates_and_preserves_old_data():
    _crear_bd_v0()
    hc = Hipercampo(_DB, namespace="default")       # los viejos quedan en 'default'
    textos = [r["text"] for r in hc.store.all(only_active=False)]
    assert any("version antigua" in t for t in textos), "no debe perder lo ya guardado"
    hc.close(); _clean()


def test_migrates_without_losing_links():
    """Una BD anterior conserva sus asociaciones (y pasan a ser 'confirmed')."""
    _crear_bd_v0()
    db = sqlite3.connect(_DB)
    now = time.time()
    db.execute("INSERT INTO memories(text,hv,created,last_access) VALUES(?,?,?,?)",
               ("otro recuerdo viejo enlazado", b"\x01" * 1250, now, now))
    db.execute("INSERT INTO links(src,dst,weight) VALUES(1,2,0.9)")
    db.commit(); db.close()

    hc = Hipercampo(_DB, namespace="default")
    vecinos = [d for d, _ in hc.store.neighbors(1)]
    assert 2 in vecinos, "el enlace anterior debe sobrevivir a la migración"
    hc.close(); _clean()


def test_records_schema_version():
    """Una BD migrada debe DECIR en qué versión está: sin eso no hay migración
    reanudable ni forma de saber qué pasos faltan."""
    from hipercampo.storage import migrations
    _crear_bd_v0()
    hc = Hipercampo(_DB, namespace="default")
    v = hc.store.db.execute("PRAGMA user_version").fetchone()[0]
    assert v == migrations.SCHEMA_VERSION, f"esquema sin versionar: {v}"
    hc.close(); _clean()


def test_second_migration_is_noop():
    """Idempotencia: reabrir una BD ya migrada no vuelve a tocar el esquema."""
    _crear_bd_v0()
    hc = Hipercampo(_DB, namespace="default"); hc.close()
    hc = Hipercampo(_DB, namespace="default")     # segunda apertura
    textos = [r["text"] for r in hc.store.all(only_active=False)]
    assert any("version antigua" in t for t in textos), f"se perdieron datos: {textos}"
    salud = hc.health()
    assert salud["healthy"] is True, salud
    hc.close(); _clean()


def test_creates_backup_before_migration():
    """Si la migración destruyera algo, los recuerdos siguen en la copia."""
    _crear_bd_v0()
    hc = Hipercampo(_DB, namespace="default")
    hc.close()
    copia = Path(_DB + ".bak-v0")
    assert copia.exists(), "migró una BD con datos sin respaldarla"
    db = sqlite3.connect(str(copia))
    n = db.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
    db.close(); copia.unlink(missing_ok=True)
    assert n >= 1, "la copia previa está vacía"
    _clean()


def test_normalizes_invalid_link_states():
    """Una BD vieja con estados raros queda normalizada (migración 005)."""
    _crear_bd_v0()
    db = sqlite3.connect(_DB)
    now = time.time()
    db.execute("INSERT INTO memories(text,hv,created,last_access) VALUES(?,?,?,?)",
               ("segundo recuerdo viejo", b"" * 1250, now, now))
    db.execute("INSERT INTO links(src,dst,weight) VALUES(1,2,0.8)")
    db.commit(); db.close()
    hc = Hipercampo(_DB, namespace="default")
    estados = {r[0] for r in hc.store.db.execute("SELECT status FROM links")}
    assert estados <= {"proposed", "confirmed", "rejected"}, estados
    hc.close(); _clean()


def test_migrated_database_passes_integrity_check():
    """`ALTER TABLE ADD COLUMN ... NOT NULL` deja las filas viejas sin reescribir y
    algunas versiones de SQLite lo denuncian ("NULL value in memories.confidence").
    Una BD migrada tiene que salir limpia del chequeo COMPLETO."""
    _crear_bd_v0()
    hc = Hipercampo(_DB, namespace="default")
    assert hc.store.db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert hc.health(full=True)["healthy"] is True
    hc.close(); _clean()


def test_multiple_processes_open_new_database_concurrently():
    """Cuatro hilos abriendo la MISMA base recién creada no deben pelearse por el
    lock migrando lo que no hay que migrar (lo destapó CI en Linux)."""
    import threading
    _clean()
    errores = []

    def abrir(i):
        try:
            hc = Hipercampo(_DB, namespace=f"n{i}")
            hc.remember(f"recuerdo del hilo numero {i} para probar concurrencia", 0.5)
            hc.close()
        except Exception as e:                       # noqa: BLE001
            errores.append(f"hilo {i}: {e}")

    hilos = [threading.Thread(target=abrir, args=(i,)) for i in range(4)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    assert not errores, errores
    hc = Hipercampo(_DB, namespace="n0")
    assert hc.store.db.execute("PRAGMA user_version").fetchone()[0] == Store_version()
    hc.close(); _clean()


def Store_version():
    from hipercampo.storage import migrations
    return migrations.SCHEMA_VERSION


def test_migration_creates_versioned_surprise_state():
    _crear_bd_v0()
    hc = Hipercampo(_DB, namespace="default")
    tablas = {row[0] for row in hc.store.db.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    )}
    assert {"surprise_counts", "surprise_history"} <= tablas
    assert hc.store.db.execute("PRAGMA user_version").fetchone()[0] >= 7   # created at v7
    total = hc.surprise.total
    assert total > 0
    hc.close()
    reopened = Hipercampo(_DB, namespace="default")
    assert reopened.surprise.total == total
    reopened.close(); _clean()


def test_can_write_after_migration():
    _crear_bd_v0()
    hc = Hipercampo(_DB, namespace="default")
    r = hc.remember("algo nuevo despues de migrar el esquema viejo", 0.6)
    assert r["stored"] is True
    hc.close(); _clean()


def _texts(path) -> list[str]:
    db = sqlite3.connect(str(path))
    try:
        return [r[0] for r in db.execute("SELECT text FROM memories")]
    finally:
        db.close()


def test_a_stale_backup_does_not_stand_in_for_a_new_one():
    """A .bak-v0 left by an EARLIER database made the backup step skip: a
    different v0 database at the same path migrated with no copy at all, and
    the error message pointed at the stale one."""
    _crear_bd_v0()
    Hipercampo(_DB, namespace="default").close()          # FIRST: bak-v0 written
    for suf in ("", "-wal", "-shm"):
        Path(_DB + suf).unlink(missing_ok=True)
    db = sqlite3.connect(_DB)                              # SECOND v0 db, same path
    db.executescript("""
        CREATE TABLE memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT 'episodic', hv BLOB NOT NULL,
            novelty REAL NOT NULL DEFAULT 1.0, importance REAL NOT NULL DEFAULT 0.5,
            strength REAL NOT NULL DEFAULT 1.0, access_count INTEGER NOT NULL DEFAULT 0,
            created REAL NOT NULL, last_access REAL NOT NULL,
            consolidated INTEGER NOT NULL DEFAULT 0);
    """)
    now = time.time()
    db.execute("INSERT INTO memories(text,hv,created,last_access) VALUES(?,?,?,?)",
               ("SEGUNDA base de datos", b"\x00" * 1250, now, now))
    db.commit(); db.close()
    Hipercampo(_DB, namespace="default").close()
    baks = list(Path(_DB).parent.glob(Path(_DB).name + ".bak-v0*"))
    assert any("SEGUNDA base de datos" in " ".join(_texts(b)) for b in baks), \
        "the second database migrated without a pre-migration copy"
    assert any("version antigua" in " ".join(_texts(b)) for b in baks), "the first copy was lost"
    _clean()


def test_a_v9_memory_with_data_migrates_to_reflexes():
    """Step 10 used `executescript`, which COMMITS first and drops the savepoint
    `migrate` wraps every step in: a fresh database was fine, and the real
    1,600-memory v9 database failed to open with "no such savepoint"."""
    _clean()
    hc = Hipercampo(_DB, namespace="default")
    hc.remember("a memory that already lived at schema nine", 0.7)
    hc.close()
    db = sqlite3.connect(_DB)
    db.execute("DROP TABLE reflexes")
    db.execute("DROP TABLE reflex_fires")
    db.execute("PRAGMA user_version = 9")
    db.commit(); db.close()
    hc = Hipercampo(_DB, namespace="default")
    try:
        tables = {r[0] for r in hc.store.db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"reflexes", "reflex_fires"} <= tables, tables
        assert hc.store.db.execute("PRAGMA user_version").fetchone()[0] == Store_version()
        assert any("schema nine" in r["text"] for r in hc.store.all(only_active=False))
    finally:
        hc.close(); _clean()


def test_an_old_kind_index_is_rebuilt():
    """CREATE INDEX IF NOT EXISTS keeps a v0 idx_kind(kind, consolidated)
    forever, so namespace-scoped reads never used it."""
    _crear_bd_v0()
    db = sqlite3.connect(_DB)
    db.execute("CREATE INDEX idx_kind ON memories(kind, consolidated)")
    db.commit(); db.close()
    hc = Hipercampo(_DB, namespace="default")
    cols = [r[2] for r in hc.store.db.execute("PRAGMA index_info(idx_kind)")]
    hc.close(); _clean()
    assert cols == ["namespace", "kind", "consolidated"], cols


def test_a_read_only_current_database_with_no_version_opens():
    """Current columns but user_version=0 on read-only media: the read-only
    error came wrapped in RuntimeError, so the read-only exemption never applied."""
    import os
    import stat
    _clean()
    hc = Hipercampo(_DB, namespace="default")
    hc.remember("un recuerdo en un disco de solo lectura", 0.6)
    hc.close()
    db = sqlite3.connect(_DB)
    db.execute("PRAGMA journal_mode=DELETE")
    db.execute("PRAGMA user_version = 0")
    db.commit(); db.close()
    for suf in ("-wal", "-shm"):
        Path(_DB + suf).unlink(missing_ok=True)
    os.chmod(_DB, stat.S_IREAD)
    try:
        hc = Hipercampo(_DB, namespace="default")
        texts = [r["text"] for r in hc.store.all(only_active=False)]
        hc.close()
        assert any("solo lectura" in t for t in texts)
    finally:
        os.chmod(_DB, stat.S_IREAD | stat.S_IWRITE)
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
