"""
forget() frente a otro proceso que refuerza la misma memoria a la vez.

forget leía las filas, calculaba la fuerza decaída y la escribía en absoluto:
un refuerzo confirmado por otro proceso entre la lectura y la escritura se
perdía en silencio (y la memoria reforzada podía incluso quedar dormida).

Ejecuta:  python tests/cycle/test_forget_race.py
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/

import helpers  # noqa: E402,F401
from hipercampo.cycle.memory import Hipercampo             # noqa: E402

_DB = "data/_test_forget_race.db"


def test_a_concurrent_reinforcement_survives_forget():
    for suf in ("", "-wal", "-shm"):
        Path(_DB + suf).unlink(missing_ok=True)
    a = Hipercampo(_DB)
    b = Hipercampo(_DB)                         # another process on the same DB
    try:
        mid = a.remember("el despliegue de staging usa la rama release", 0.5)["id"]
        month_ago = time.time() - 30 * 86400
        a.store.db.execute("UPDATE memories SET last_access=?, created=? WHERE id=?",
                           (month_ago, month_ago, mid))
        a.store.db.commit()

        read = a.store.all

        def all_then_someone_reinforces(*args, **kw):
            rows = read(*args, **kw)
            b.store.reinforce(mid, boost=5.0)   # lands after forget has read
            return rows

        a.store.all = all_then_someone_reinforces
        a.forget()
        a.store.all = read

        row = b.store.db.execute("SELECT strength, dormant FROM memories WHERE id=?",
                                 (mid,)).fetchone()
        assert row["strength"] >= 5.0, f"reinforcement lost: strength={row['strength']}"
        assert row["dormant"] == 0, "a memory reinforced meanwhile went dormant"
    finally:
        a.close()
        b.close()


if __name__ == "__main__":
    test_a_concurrent_reinforcement_survives_forget()
    print("OK")
