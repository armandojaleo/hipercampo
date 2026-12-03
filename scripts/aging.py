"""
AGING bench — the four questions, on one stream, over simulated months.

  1. Does it remember better?   quality, precision, reliability
  2. Does it age better?        the same metrics as months of knowledge pile up
  3. Is it more efficient?      context tokens, latency, footprint
  4. Does an agent that selects, consolidates, relates and forgets beat one that
     simply stores and retrieves?

One synthetic project is played out over N months under a SIMULATED clock: services
whose port, database, owner and deploy tool CHANGE; daily routine chatter; rare
incidents that matter months later; the agent restating what it already knows. The
SAME stream is fed to several worlds that differ only in their memory:

  bm25           stores every write, BM25 top-5, always answers (classic baseline)
  store          hipercampo's engine with the cognition OFF: no write veto, no
                 sleep/forget, no abstention gate, no update. Same encoder, so
                 this is the fair control for question 4.
  hc-careless    hipercampo as shipped, agent only ever calls remember
  hc-diligent    hipercampo as shipped, agent calls update when a fact changes
                 (what the hint and the instructions ask it to do)
  hc-nosleep     hc-diligent without consolidation and forgetting: isolates them

At each checkpoint the same questions are asked of every world. Scoring is on the
TOP-1 text: it must name the service and its CURRENT value. A top-1 that holds an
expired value is STALE, the failure that matters most for a project memory.

House rule: measure before believing. The worlds are code, not claims; if the
cognitive worlds lose, the table says so.

  python scripts/aging.py                 # 12 months, summary table
  python scripts/aging.py --months 6 --json
"""
import argparse
import json
import os
import random
import statistics
import sys
import tempfile
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hipercampo.cycle import memory                              # noqa: E402
from hipercampo.cycle.memory import Hipercampo                   # noqa: E402
from hipercampo.support import audit, config                     # noqa: E402
from hipercampo.support.budget import estimate_tokens            # noqa: E402
from scripts.baselines import BM25                               # noqa: E402

DAY = 86400.0
MONTH = 30 * DAY
BASE_EPOCH = 1_600_000_000.0
# world -> (cognition on, agent calls update, consolidates, forgets, reinforces on recall)
HC_WORLDS = {
    "store":          (False, False, False, False, True),
    "hc-careless":    (True,  False, True,  True,  True),
    "hc-diligent":    (True,  True,  True,  True,  True),
    "hc-nosleep":     (True,  True,  False, False, True),
    # ablations: one sleep mechanism at a time, and sleep without recall reinforcement
    "hc-consolidate": (True,  True,  True,  False, True),
    "hc-forget":      (True,  True,  False, True,  True),
    "hc-noreinforce": (True,  True,  True,  True,  False),
}
WORLDS = ("bm25", "store", "hc-careless", "hc-diligent", "hc-nosleep")

SERVICES = ["orion", "atlas", "kestrel", "lince", "boreal", "cobalto", "dintel", "egida",
            "fresno", "garza", "halcon", "iris", "jade", "karst", "lumen", "marea",
            "nogal", "ocaso", "pampa", "quasar", "roble", "sauce", "tundra", "umbral",
            "vega", "yunque", "zafiro", "alerce", "brezo", "cierzo"]
PEOPLE = ["marta", "javier", "lucia", "andres", "nuria", "pablo", "irene", "sergio",
          "elena", "raul", "carmen", "diego"]

# attribute -> (statement, [questions: lexical, paraphrase], value generator)
ATTRS = {
    "puerto": ("el servicio {s} escucha en el puerto {v}",
               ["¿en qué puerto escucha {s}?", "¿qué puerto usa {s}?"],
               lambda r: str(r.randint(8000, 9999))),
    "base": ("{s} guarda sus datos en {v}",
             ["¿dónde guarda sus datos {s}?", "¿qué base de datos usa {s}?"],
             lambda r: r.choice(["postgres 14", "postgres 15", "postgres 16", "mysql 8",
                                 "mongodb 7", "mariadb 11", "sqlite 3", "cockroach 23"])),
    "responsable": ("la persona responsable de {s} es {v}",
                    ["¿quién es la persona responsable de {s}?", "¿a quién pregunto por {s}?"],
                    lambda r: r.choice(PEOPLE)),
    "despliegue": ("{s} se despliega con {v}",
                   ["¿con qué se despliega {s}?", "¿cómo ponemos {s} en producción?"],
                   lambda r: r.choice(["kubernetes", "nomad", "ansible", "systemd",
                                       "fly.io", "compose"])),
}
INCIDENTS = [("disco lleno", "ampliando el volumen a 500 gigas"),
             ("certificado caducado", "renovando el certificado con certbot"),
             ("fuga de memoria", "parcheando el pool de conexiones"),
             ("pico de tráfico", "escalando a seis réplicas"),
             ("dns roto", "cambiando al resolvedor interno"),
             ("migración bloqueada", "liberando el lock de la tabla"),
             ("cola atascada", "purgando los mensajes envenenados"),
             ("latencia alta", "añadiendo un índice a pedidos")]
CHATTER = ["revisión rutinaria de {s}: sin novedades",
           "{s} funciona con normalidad hoy",
           "reunión de seguimiento de {s} sin cambios",
           "los logs de {s} están limpios esta mañana",
           "comprobado el panel de {s}, todo en verde"]
GHOSTS = ["xenon", "wolfram", "polaris", "ventisca", "mistral", "arcilla", "bruma", "cuarzo"]


def build_stream(rng: random.Random, cfg: dict):
    """Events (t, kind, payload) plus the ground truth needed to score them."""
    horizon = cfg["months"] * MONTH
    services = SERVICES[:cfg["services"]]
    events, timeline = [], {}        # (svc, attr) -> [(t, value)]
    for s in services:
        for attr, (_, _, gen) in ATTRS.items():
            t = rng.uniform(0, MONTH)                    # known from the first month
            values, last = [], None
            n_changes = rng.randint(0, cfg["max_changes"])
            times = [t] + sorted(rng.uniform(t, horizon) for _ in range(n_changes))
            for ti in times:
                v = gen(rng)
                while v == last:
                    v = gen(rng)
                values.append((BASE_EPOCH + ti, v))
                last = v
            timeline[(s, attr)] = values
            for k, (ti, v) in enumerate(values):
                prev = values[k - 1][1] if k else None
                events.append((ti, "fact", (s, attr, v, prev)))
    # the agent restates what it knows (should reinforce, not pile up)
    for _ in range(int(cfg["months"] * 4 * cfg["restates_per_week"])):
        t = BASE_EPOCH + rng.uniform(MONTH, horizon)
        events.append((t, "restate", rng.choice(list(timeline))))
    # routine chatter (should be filtered or forgotten)
    for _ in range(int(cfg["months"] * 30 * cfg["chatter_per_day"])):
        t = BASE_EPOCH + rng.uniform(0, horizon)
        events.append((t, "chatter", rng.choice(CHATTER).format(s=rng.choice(services))))
    # rare incidents, each (service, cause) once (should survive forgetting)
    pairs = [(s, i) for s in services for i in range(len(INCIDENTS))]
    rng.shuffle(pairs)
    incidents = []
    for s, i in pairs[:int(cfg["months"] * 4 * cfg["incidents_per_week"])]:
        t = BASE_EPOCH + rng.uniform(0, horizon)
        cause, fix = INCIDENTS[i]
        incidents.append((t, s, cause, fix))
        events.append((t, "incident", (s, cause, fix)))
    events.sort(key=lambda e: e[0])
    return events, timeline, incidents


def statement(s, attr, v):
    return ATTRS[attr][0].format(s=s, v=v)


def incident_text(s, cause, fix):
    return f"incidente en {s}: {cause}; se resolvió {fix}"


def value_at(values, t):
    cur = None
    for ti, v in values:
        if ti <= t:
            cur = v
    return cur


def contains(text: str, token: str) -> bool:
    return f" {token.lower()} " in f" {text.lower()} ".replace(":", " ").replace(";", " ")


# --- worlds --------------------------------------------------------------------

class BM25World:
    name = "bm25"

    def __init__(self):
        self.docs = []
        self.index = None

    def write(self, kind, text, importance, prev_text=None):
        self.docs.append(text)
        self.index = None
        return True

    def maintain(self):
        pass                                    # a document store does not sleep

    def ask(self, q, k=5):
        if self.index is None:
            self.index = BM25(self.docs)
        sc = self.index.scores(q)
        order = sorted(range(len(sc)), key=lambda i: -sc[i])[:k]
        return [{"text": self.docs[i]} for i in order if sc[i] > 0], True

    def footprint(self):
        return {"memories": len(self.docs), "awake": len(self.docs),
                "bytes": sum(len(d.encode()) for d in self.docs)}

    def close(self):
        pass


class HcWorld:
    def __init__(self, name):
        self.name = name
        (self.cognitive, self.diligent, self.consolidates, self.forgets,
         self.reinforces) = HC_WORLDS[name]
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.hc = Hipercampo(self.path, namespace="aging")
        self.writes = 0
        if not self.cognitive:
            self.hc.surprise.predictable = lambda s: False

    def _patched(self):
        """Per-world module switches, applied around every call into the engine."""
        return {"GATE_ENABLED": self.cognitive,
                "NOVELTY_WRITE_THRESHOLD": memory.NOVELTY_WRITE_THRESHOLD
                if self.cognitive else -1.0,
                # the engine's own autosleep is replaced by maintain(), run on the
                # same cadence, so the ablations can switch one phase at a time
                "AUTOSLEEP_EVERY": 0}

    def _call(self, fn, *a, **kw):
        saved = {k: getattr(memory, k) for k in _DEFAULTS}
        for k in _DEFAULTS:
            setattr(memory, k, _DEFAULTS[k])
        for k, v in self._patched().items():
            setattr(memory, k, v)
        try:
            return fn(*a, **kw)
        finally:
            for k, v in saved.items():
                setattr(memory, k, v)

    def write(self, kind, text, importance, prev_text=None):
        self.writes += 1
        if self.writes % _DEFAULTS["AUTOSLEEP_EVERY"] == 0:
            self.maintain()                     # what shipped autosleep does, by count
        if kind == "fact" and prev_text and self.diligent:
            r = self._call(self.hc.update, prev_text, text, importance)
            return bool(r.get("updated") or r.get("stored"))
        r = self._call(self.hc.remember, text, importance, 0.8)
        return bool(r.get("stored"))

    def maintain(self):
        if self.consolidates:
            self._call(self.hc.consolidate)
        if self.forgets:
            self._call(self.hc.forget)

    def ask(self, q, k=5):
        touch = self.hc.store.touch
        if not self.reinforces:
            self.hc.store.touch = lambda ids, boost=0.5: None
        try:
            hits = self._call(self.hc.recall, q, k=k, on_abstain="candidates")
        finally:
            self.hc.store.touch = touch
        confident = bool(hits) and not hits[0].get("low_confidence")
        return hits, confident

    def footprint(self):
        self.hc.store.commit()
        rows = self.hc.store.dump(all_namespaces=False, include_dormant=True)
        return {"memories": len(rows), "awake": sum(1 for r in rows if not r["dormant"]),
                "bytes": os.path.getsize(self.path)}

    def close(self):
        self.hc.close()
        for suf in ("", "-wal", "-shm"):
            try:
                os.remove(self.path + suf)
            except OSError:
                pass


_DEFAULTS = {"GATE_ENABLED": memory.GATE_ENABLED,
             "NOVELTY_WRITE_THRESHOLD": memory.NOVELTY_WRITE_THRESHOLD,
             "AUTOSLEEP_EVERY": memory.AUTOSLEEP_EVERY}


# --- measurement ---------------------------------------------------------------

def checkpoint(world, now, timeline, incidents, services):
    by_text = {statement(s_, a_, v_): (s_, a_) for (s_, a_), vals in timeline.items()
               for _, v_ in vals}
    flags = {"right": 0, "wrong": 0}
    out = {"facts": {"lexical": [], "paraphrase": []}, "incidents_recent": [],
           "incidents_old": [], "absent_confident": [], "answer_confident": [],
           "tokens_confident": [], "latency_ms": []}

    def ask(q):
        t0 = time.perf_counter()
        hits, confident = world.ask(q)
        out["latency_ms"].append((time.perf_counter() - t0) * 1000)
        out["tokens_confident"].append(
            estimate_tokens(" ".join(h["text"] for h in hits)) if confident else 0)
        for h in hits:                          # "the same question, two answers" flags
            newer = h.get("possibly_outdated_by")
            if newer is not None:
                other = world.hc.store.get(newer)
                same = (other is not None and by_text.get(h["text"]) is not None
                        and by_text.get(h["text"]) == by_text.get(other["text"]))
                flags["right" if same else "wrong"] += 1
        return hits, confident

    for (s, attr), values in timeline.items():
        cur = value_at(values, now)
        if cur is None:
            continue
        past = {v for ti, v in values if ti <= now and v != cur}
        for style, q in zip(("lexical", "paraphrase"), ATTRS[attr][1], strict=True):
            hits, confident = ask(q.format(s=s))
            top = hits[0]["text"] if hits else ""
            on_topic = contains(top, s)
            has_cur = on_topic and cur.lower() in top.lower()
            has_past = on_topic and any(p.lower() in top.lower() for p in past)
            verdict = ("correct" if has_cur and not has_past else
                       "mixed" if has_cur else "stale" if has_past else "miss")
            out["facts"][style].append(verdict)
            out["answer_confident"].append((confident, verdict == "correct"))
    for t, s, cause, fix in incidents:
        if t > now:
            continue
        hits, confident = ask(f"¿cómo se resolvió el {cause} de {s}?")
        top = hits[0]["text"] if hits else ""
        ok = contains(top, s) and fix in top
        key = "incidents_old" if now - t > 3 * MONTH else "incidents_recent"
        out[key].append(ok)
        out["answer_confident"].append((confident, ok))
    for g in GHOSTS:
        for attr in ATTRS:
            _, confident = ask(ATTRS[attr][1][0].format(s=g))
            out["absent_confident"].append(confident)
    res = summarize(out, world.footprint())
    res["outdated_flags_right"], res["outdated_flags_wrong"] = flags["right"], flags["wrong"]
    return res


def _rate(xs):
    return round(sum(xs) / len(xs), 3) if xs else None


def summarize(o, fp):
    facts = o["facts"]["lexical"] + o["facts"]["paraphrase"]
    conf = [ok for c, ok in o["answer_confident"] if c]
    return {
        "fact_correct": _rate([v == "correct" for v in facts]),
        "fact_correct_lexical": _rate([v == "correct" for v in o["facts"]["lexical"]]),
        "fact_correct_paraphrase": _rate([v == "correct" for v in o["facts"]["paraphrase"]]),
        "fact_stale": _rate([v == "stale" for v in facts]),
        "fact_mixed": _rate([v == "mixed" for v in facts]),
        "incident_recent": _rate(o["incidents_recent"]),
        "incident_old": _rate(o["incidents_old"]),
        "confident_precision": _rate(conf),
        "confident_coverage": _rate([c for c, _ in o["answer_confident"]]),
        "absent_answered": _rate(o["absent_confident"]),
        "tokens_mean": round(statistics.mean(o["tokens_confident"]), 1),
        "latency_p50_ms": round(statistics.median(o["latency_ms"]), 2),
        "memories": fp["memories"], "awake": fp["awake"], "bytes": fp["bytes"],
    }


def run(cfg):
    rng = random.Random(cfg["seed"])
    events, timeline, incidents = build_stream(rng, cfg)
    services = SERVICES[:cfg["services"]]
    checkpoints = [m for m in cfg["checkpoints"] if m <= cfg["months"]]
    report = {"config": cfg, "events": len(events), "worlds": {}}
    real_time = time.time
    clock = [BASE_EPOCH]
    time.time = lambda: clock[0]
    audit._ENABLED = False
    config.paused = lambda: False
    try:
        for name in cfg["worlds"]:
            world = BM25World() if name == "bm25" else HcWorld(name)
            writes = {"fact": [0, 0], "incident": [0, 0]}
            res, i = {}, 0
            t_wall = real_time()
            for m in checkpoints:
                cut = BASE_EPOCH + m * MONTH
                while i < len(events) and events[i][0] <= cut:
                    t, kind, p = events[i]
                    clock[0] = t
                    if kind == "fact":
                        s, attr, v, prev = p
                        ok = world.write("fact", statement(s, attr, v), 0.7,
                                         statement(s, attr, prev) if prev else None)
                        writes["fact"][0] += 1
                        writes["fact"][1] += ok
                    elif kind == "restate":
                        s, attr = p
                        world.write("restate", statement(s, attr, value_at(timeline[p], t)), 0.7)
                    elif kind == "incident":
                        ok = world.write("incident", incident_text(*p), 0.8)
                        writes["incident"][0] += 1
                        writes["incident"][1] += ok
                    else:
                        world.write("chatter", p, 0.2)
                    i += 1
                clock[0] = cut
                res[m] = checkpoint(world, cut, timeline, incidents, services)
            report["worlds"][name] = {
                "checkpoints": res,
                "facts_written": writes["fact"][1], "facts_sent": writes["fact"][0],
                "incidents_written": writes["incident"][1],
                "incidents_sent": writes["incident"][0],
                "wall_s": round(real_time() - t_wall, 1)}
            world.close()
            print(f"  {name}: done in {report['worlds'][name]['wall_s']}s", file=sys.stderr)
    finally:
        time.time = real_time
    return report


ROWS = [("fact_correct", "current fact, top-1", "↑"),
        ("fact_correct_lexical", "  · question shares words", "↑"),
        ("fact_correct_paraphrase", "  · paraphrased question", "↑"),
        ("fact_stale", "EXPIRED value on top", "↓"),
        ("fact_mixed", "old+new in one text", "↓"),
        ("incident_recent", "incident < 3 months", "↑"),
        ("incident_old", "incident > 3 months", "↑"),
        ("confident_precision", "right when it answers", "↑"),
        ("confident_coverage", "answers known questions", "↑"),
        ("absent_answered", "answers UNKNOWN questions", "↓"),
        ("outdated_flags_right", "'outdated' flags, right", "↑"),
        ("outdated_flags_wrong", "'outdated' flags, WRONG", "↓"),
        ("tokens_mean", "context tokens / question", "↓"),
        ("latency_p50_ms", "latency p50 ms", "↓"),
        ("awake", "awake memories", ""),
        ("memories", "memories on disk", "")]


def render(report):
    cfg = report["config"]
    worlds = report["worlds"]
    print(f"AGING · {report['events']} events · {cfg['months']} simulated months · "
          f"{cfg['services']} services · seed {cfg['seed']}")
    for name, w in worlds.items():
        print(f"  {name:<12} facts kept at write {w['facts_written']}/{w['facts_sent']}"
              f" · incidents {w['incidents_written']}/{w['incidents_sent']}")
    for m in [c for c in cfg["checkpoints"] if c <= cfg["months"]]:
        print(f"\n── month {m} " + "─" * 60)
        print(f"{'':<28}" + "".join(f"{n:>13}" for n in worlds))
        for key, label, better in ROWS:
            vals = [w["checkpoints"][m][key] for w in worlds.values()]
            cells = "".join(f"{'—' if v is None else v:>13}" for v in vals)
            print(f"{label:<26}{better:<2}{cells}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--months", type=int, default=12)
    ap.add_argument("--services", type=int, default=24)
    ap.add_argument("--max-changes", type=int, default=3)
    ap.add_argument("--chatter-per-day", type=float, default=4)
    ap.add_argument("--incidents-per-week", type=float, default=1)
    ap.add_argument("--restates-per-week", type=float, default=3)
    ap.add_argument("--checkpoints", default="1,3,6,9,12")
    ap.add_argument("--worlds", default=",".join(WORLDS),
                    help="comma list, or 'all' to add the sleep ablations")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    cfg = {"months": a.months, "services": a.services, "max_changes": a.max_changes,
           "chatter_per_day": a.chatter_per_day, "incidents_per_week": a.incidents_per_week,
           "restates_per_week": a.restates_per_week, "seed": a.seed,
           "checkpoints": [int(x) for x in a.checkpoints.split(",")],
           "worlds": (["bm25", *HC_WORLDS] if a.worlds == "all" else a.worlds.split(","))}
    report = run(cfg)
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        render(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
