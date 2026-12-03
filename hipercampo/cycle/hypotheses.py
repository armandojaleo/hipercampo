"""
The hypothesis log: predict before measuring, record what happened, and be told
when a new idea is one already tried.

A memory of WHAT is known says nothing about how well its owner PREDICTS, nor
that an idea already failed. Both cost real time on 2026-12-03: three predictions
about this engine were wrong in one day (a general synonym lexicon would help; it
sank the benchmark. Forgetting was dropping facts; it was reinforcement. 'Same
subject' was enough to consolidate; it was not), and a conclusion from September
(abstention is structural, not a threshold) was re-derived from scratch.

What a careful person does about that: write the expectation down BEFORE the
experiment, compare it with the result, and keep score. Over time the score says
where intuition is miscalibrated, and an idea that looks like a refuted one gets
stopped at the door with what happened last time.

  predict(claim, because, confidence) -> id, plus `been_here`: similar earlier
      predictions (resolved: with their outcome; open: still pending)
  outcome(id, right | wrong | partly, what_happened) -> calibration
  calibration() -> hit rate against stated confidence, Brier score, by bucket

Each prediction is ALSO a memory ("prediction #N (open, 70%): ..."), so recall
and the hook find it like anything else; its outcome supersedes it with the
result. Predictions belong to the project that made them, like every write.
"""

import time

import numpy as np

from ..core.encoder import encode_text
from ..core.vsa import similarity_batch
from ..support import audit, config

# Similar enough to be "this idea again". Measured on pairs of real hypotheses
# (2026-12-03): related 0.62-0.76, unrelated 0.51-0.54 (lexical encoder).
DEJA_VU_SIMILARITY = 0.60
DEJA_VU_MAX = 3

RESULTS = {"right": 1.0, "partly": 0.5, "wrong": 0.0}
_ALIASES = {"correct": "right", "true": "right", "acertada": "right", "acierto": "right",
            "cierta": "right", "si": "right", "sí": "right",
            "partial": "partly", "parcial": "partly", "parcialmente": "partly",
            "incorrect": "wrong", "false": "wrong", "fallida": "wrong", "fallo": "wrong",
            "falsa": "wrong", "error": "wrong", "no": "wrong"}
_BUCKETS = ((0.0, 0.5), (0.5, 0.7), (0.7, 0.9), (0.9, 1.01))
_PAUSED = "paused: hipercampo is not recording (hipercampo resume to continue)"


def _clip_conf(x) -> float:
    try:
        return min(0.99, max(0.01, float(x)))
    except (TypeError, ValueError):
        return 0.7


def _rows(store, status: str | None = None) -> list:
    q = "SELECT * FROM predictions WHERE namespace = ?"
    args: list = [store.namespace]
    if status:
        q += " AND status = ?"
        args.append(status)
    return list(store.db.execute(q + " ORDER BY id", args))


def _memory_text(pid: int, claim: str, because: str, confidence: float,
                 status: str = "open", outcome: str = "") -> str:
    head = (f"prediction #{pid} (open, {confidence:.0%})" if status == "open"
            else f"prediction #{pid} ({status.upper()}, predicted at {confidence:.0%})")
    text = f"{head}: {claim}"
    if because:
        text += f" — because: {because}"
    if outcome:
        text += f" — outcome: {outcome}"
    return text


def been_here(store, claim: str, exclude: int | None = None) -> list[dict]:
    """Earlier predictions of this project that look like `claim`."""
    rows = [r for r in _rows(store) if r["id"] != exclude]
    if not rows:
        return []
    mat = np.stack([encode_text(r["claim"]) for r in rows])
    sims = similarity_batch(encode_text(claim), mat)
    order = np.argsort(-sims)
    out = []
    for i in order[:DEJA_VU_MAX]:
        if sims[i] < DEJA_VU_SIMILARITY:
            break
        r = rows[int(i)]
        item = {"id": r["id"], "claim": r["claim"], "status": r["status"],
                "confidence": r["confidence"], "similarity": round(float(sims[i]), 3)}
        if r["status"] != "open":
            item["outcome"] = r["outcome"]
        out.append(item)
    return out


def predict(hc, claim: str, because: str = "", confidence: float = 0.7) -> dict:
    from .memory import _sanitize, _validate_text
    if config.paused():
        return {"stored": False, "paused": True, "reason": _PAUSED}
    claim = _validate_text(_sanitize(claim))
    because = _sanitize(because or "").strip()
    confidence = _clip_conf(confidence)
    store = hc.store
    seen = been_here(store, claim)
    with store.transaction():
        cur = store.db.execute(
            "INSERT INTO predictions(namespace, created, claim, because, confidence, status) "
            "VALUES (?, ?, ?, ?, ?, 'open')",
            (store.namespace, time.time(), claim, because, confidence))
        pid = int(cur.lastrowid)
    r = hc.remember(_memory_text(pid, claim, because, confidence), 0.75, 0.9)
    mem_id = r.get("id") or r.get("reinforced_id")
    with store.transaction():
        store.db.execute("UPDATE predictions SET memory_id = ? WHERE id = ?", (mem_id, pid))
    audit.log("predict", f"#{pid} open", confidence=confidence, been_here=len(seen) or None)
    out = {"id": pid, "status": "open", "confidence": confidence, "been_here": seen,
           "next": f"when it is measured: hc_outcome({pid}, 'right'|'wrong'|'partly', "
                   "'what happened')"}
    if any(b["status"] == "wrong" for b in seen):
        out["warning"] = ("A similar idea was already tried and failed: read its "
                          "outcome before spending time on this one.")
    return out


def outcome(hc, prediction_id: int, result: str, what_happened: str = "") -> dict:
    from .memory import _sanitize
    if config.paused():
        return {"resolved": False, "paused": True, "reason": _PAUSED}
    key = str(result or "").strip().lower()
    status = _ALIASES.get(key, key)
    if status not in RESULTS:
        return {"error": f"result must be one of {sorted(RESULTS)}", "got": result}
    store = hc.store
    try:
        pid = int(prediction_id)
    except (TypeError, ValueError):
        return {"error": f"invalid prediction id: {prediction_id!r}"}
    row = store.db.execute("SELECT * FROM predictions WHERE id = ? AND namespace = ?",
                           (pid, store.namespace)).fetchone()
    if row is None:
        return {"error": f"no prediction #{pid} in this project"}
    if row["status"] != "open":
        return {"error": f"prediction #{pid} was already resolved as {row['status']}",
                "outcome": row["outcome"],
                "hint": "a new measurement is a new prediction: hc_predict it"}
    what = _sanitize(what_happened or "").strip()
    with store.transaction():
        store.db.execute(
            "UPDATE predictions SET status = ?, outcome = ?, resolved_at = ? "
            "WHERE id = ? AND namespace = ?",
            (status, what, time.time(), pid, store.namespace))
    text = _memory_text(pid, row["claim"], row["because"], row["confidence"], status, what)
    if row["memory_id"] is not None and store.get(row["memory_id"]) is not None:
        hc.update("", text, importance=0.8, memory_id=row["memory_id"], confidence=0.9)
    else:
        hc.remember(text, 0.8, 0.9)
    audit.log("outcome", f"#{pid} {status}")
    out = {"resolved": True, "id": pid, "claim": row["claim"], "status": status,
           "calibration": calibration(store)}
    if status != "right":
        out["hint"] = ("If this taught a rule worth keeping, hc_learn it: the next "
                       "similar idea will be shown this outcome either way.")
    return out


def calibration(store) -> dict:
    """How well this project's predictions matched their stated confidence."""
    resolved = [r for r in _rows(store) if r["status"] != "open"]
    still_open = _rows(store, "open")
    out: dict = {"resolved": len(resolved), "open": len(still_open)}
    if still_open:
        oldest = min(r["created"] for r in still_open)
        out["oldest_open_days"] = round((time.time() - oldest) / 86400, 1)
    if not resolved:
        out["summary"] = "no resolved predictions yet"
        return out
    scores = np.array([RESULTS[r["status"]] for r in resolved])
    conf = np.array([r["confidence"] for r in resolved])
    hit, mean_conf = float(scores.mean()), float(conf.mean())
    out.update({
        "hit_rate": round(hit, 3),
        "mean_confidence": round(mean_conf, 3),
        "overconfidence": round(mean_conf - hit, 3),
        "brier": round(float(np.mean((conf - scores) ** 2)), 4),
        "by_confidence": [
            {"range": f"{lo:.0%}-{min(hi, 1):.0%}", "n": int(m.sum()),
             "hit_rate": round(float(scores[m].mean()), 3)}
            for lo, hi in _BUCKETS
            if (m := (conf >= lo) & (conf < hi)).any()],
    })
    gap = mean_conf - hit
    lean = ("overconfident" if gap > 0.1 else "underconfident" if gap < -0.1
            else "well calibrated")
    out["summary"] = (f"{len(resolved)} resolved: right {hit:.0%} of the time at a mean "
                      f"stated confidence of {mean_conf:.0%} ({lean})")
    return out
