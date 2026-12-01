"""
Does a NEW session remember what an OLD one stored? Run:
    python scripts/remembers.py          # human-readable
    python scripts/remembers.py --json   # machine-readable

End to end through the real MCP server, the way an agent uses it:

  session 1  start `python -m hipercampo.server`, store N project facts with
             hc_remember, shut the process down.
  session 2  start a FRESH server process on the same database file and ask N
             paraphrased questions (not the stored wording) plus unrelated ones.

Reported: hit@1 and hit@3 (the answer is in the top 1 / top 3 results) and false
recall (an unrelated question still got something back instead of []).

Honest limits, stated in the output too: N is small, the facts are written by us,
and the database holds only them. This shows the mechanism works across processes;
it is not a benchmark. The benchmark numbers (LongMemEval, N-sweeps) live in the
README and docs/ROADMAP.md.
"""

import json
import os
import subprocess
import sys
import tempfile

# (fact stored in session 1, paraphrased question for session 2, answer key that
# must appear in a returned memory for it to count as a hit)
FACTS = [
    ("We deploy the API to Fly.io in the Frankfurt region.",
     "where does the backend get hosted?", "Frankfurt"),
    ("The database is PostgreSQL 16; we dropped MySQL in March because of JSON support.",
     "which SQL engine do we run and why did we switch?", "PostgreSQL"),
    ("Auth uses magic links by email, no passwords, decided to cut support tickets.",
     "how do users log in?", "magic links"),
    ("The mobile app is written in Flutter so one team ships both iOS and Android.",
     "what framework is the phone app built with?", "Flutter"),
    ("Payments go through Stripe Checkout; we never store card numbers ourselves.",
     "who processes card payments?", "Stripe"),
    ("CI runs on GitHub Actions with a matrix of Linux, Windows and macOS.",
     "which operating systems does the pipeline test on?", "matrix"),
    ("Feature flags live in a YAML file reviewed in pull requests, not in a SaaS.",
     "where are feature toggles configured?", "YAML"),
    ("The staging environment resets every night at 03:00 UTC from anonymised prod data.",
     "when is the test environment wiped?", "03:00"),
    ("Error tracking is Sentry; alerts page the on-call engineer through PagerDuty.",
     "what tool reports exceptions?", "Sentry"),
    ("We pin Python to 3.12 in production because a C extension breaks on 3.13.",
     "what interpreter version runs in prod?", "3.12"),
    ("The design system uses Inter for text and a 4-pixel spacing grid.",
     "which typeface does the UI use?", "Inter"),
    ("Invoices are generated as PDFs with WeasyPrint from HTML templates.",
     "how are bills rendered to documents?", "WeasyPrint"),
    ("Search is served by Meilisearch, reindexed by a worker after each write.",
     "what engine powers full-text search?", "Meilisearch"),
    ("Background jobs run on Celery with Redis as the broker.",
     "what queues the async tasks?", "Celery"),
    ("Images are resized on upload to 3 sizes and stored in an S3 bucket.",
     "where do uploaded pictures end up?", "S3"),
    ("Translations are managed in Weblate; Catalan and Spanish are maintained by volunteers.",
     "which languages are handled by community translators?", "Catalan"),
    ("Rate limiting is 100 requests per minute per API key, enforced at the gateway.",
     "how many calls per minute can a client make?", "100 requests"),
    ("The weekly release goes out on Tuesdays after the QA sign-off.",
     "which weekday do we ship?", "Tuesday"),
    ("Logs are kept 30 days in Loki, then deleted for GDPR reasons.",
     "how long is log retention?", "30 days"),
    ("The public status page is hosted on Instatus, separate from our infra.",
     "where do customers check outages?", "Instatus"),
]

# Nothing stored answers these: the right reply is [].
UNRELATED = [
    "what is the capital of Australia?",
    "recipe for a good paella",
    "who won the 1998 football world cup?",
    "how tall is Mount Everest?",
    "best time of year to visit Japan",
    "how do I tune a guitar to drop D?",
    "what does a sommelier do?",
    "translate good morning into German",
    "how many moons does Jupiter have?",
    "tips for running a first marathon",
]


class Session:
    """One MCP server process, spoken to over stdio like a real client would."""

    def __init__(self, db: str):
        # The throwaway database is not a registered project, so the per-project
        # opt-in gate would refuse every call ("not enabled"); bypass it here only.
        env = dict(os.environ, HIPERCAMPO_DB=db, HIPERCAMPO_LOG="0",
                   HIPERCAMPO_NAMESPACE="demo", HIPERCAMPO_FORCE_ENABLED="1")
        self.p = subprocess.Popen([sys.executable, "-m", "hipercampo.server"],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, bufsize=1,
                                  encoding="utf-8", errors="replace", env=env)
        self.pid = self.p.pid
        self._id = 0
        self._rpc("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                 "clientInfo": {"name": "remembers", "version": "0"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _send(self, msg: dict) -> None:
        assert self.p.stdin is not None
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()

    def _rpc(self, method: str, params: dict) -> dict:
        self._id += 1
        self._send({"jsonrpc": "2.0", "id": self._id, "method": method, "params": params})
        assert self.p.stdout is not None
        for line in self.p.stdout:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("id") == self._id:
                if "error" in r:
                    raise RuntimeError(r["error"])
                return r["result"]
        raise RuntimeError("the server exited without answering")

    def call(self, tool: str, **args):
        res = self._rpc("tools/call", {"name": tool, "arguments": args})
        sc = res.get("structuredContent")
        if isinstance(sc, dict) and set(sc) == {"result"}:
            return sc["result"]                       # lists come wrapped
        if sc is not None:
            return sc
        # A list comes back as ONE text block PER ELEMENT; joining them gives
        # invalid JSON (and a one-element list parses as a bare dict).
        items = []
        for c in res.get("content", []):
            try:
                items.append(json.loads(c.get("text", "")))
            except ValueError:
                items.append(c.get("text", ""))
        if tool == "hc_recall":
            return items
        return items[0] if len(items) == 1 else items

    def close(self) -> None:
        try:
            if self.p.stdin:
                self.p.stdin.close()
            self.p.wait(timeout=10)
        except Exception:
            self.p.kill()


def _texts(results) -> list[str]:
    if not isinstance(results, list):
        return []
    return [str(r.get("text", "")) if isinstance(r, dict) else str(r) for r in results]


def _low(results) -> bool:
    """Did the server flag these as candidates below the answer threshold?"""
    return (isinstance(results, list) and bool(results)
            and all(isinstance(r, dict) and r.get("low_confidence") for r in results))


def run(db: str) -> dict:
    s1 = Session(db)
    stored = 0
    try:
        for fact, _, _ in FACTS:
            r = s1.call("hc_remember", text=fact, importance=0.6, confidence=0.8)
            # Strict: only an explicit stored=True counts. A default of True once
            # reported "stored 20/20" while the server refused every write.
            stored += bool(isinstance(r, dict) and r.get("stored") is True)
    finally:
        s1.close()

    s2 = Session(db)                                  # a new process: nothing in RAM
    rows, h1, h3, sure = [], 0, 0, 0
    try:
        for _fact, question, key in FACTS:
            res = s2.call("hc_recall", query=question, k=3)
            texts = _texts(res)
            rank = next((i + 1 for i, t in enumerate(texts) if key.lower() in t.lower()),
                        None)
            low = _low(res)
            h1 += rank == 1
            h3 += rank is not None
            sure += rank is not None and not low
            rows.append({"question": question, "key": key, "rank": rank,
                         "low_confidence": low})
        # Control: ask with the stored wording itself. This isolates "did it
        # persist across processes" from "does it understand a paraphrase".
        control = 0
        for fact, _, key in FACTS:
            texts = _texts(s2.call("hc_recall", query=fact, k=1))
            control += bool(texts) and key.lower() in texts[0].lower()
        # Unrelated questions. A CONFIDENT answer here is a false recall; a
        # flagged candidate is the model's to reject, and is counted apart.
        false, offered = [], 0
        for question in UNRELATED:
            res = s2.call("hc_recall", query=question, k=3)
            texts = _texts(res)
            if texts and not _low(res):
                false.append({"question": question, "got": texts[0][:80]})
            offered += bool(texts) and _low(res)
    finally:
        s2.close()

    n = len(FACTS)
    return {
        "n_facts": n, "n_questions": n, "n_unrelated": len(UNRELATED),
        "sessions": [{"pid": s1.pid, "stored": stored}, {"pid": s2.pid}],
        "control_hit_at_1": round(control / n, 3),
        "hit_at_1": round(h1 / n, 3), "hit_at_3": round(h3 / n, 3),
        "confident_hit_at_3": round(sure / n, 3),
        "false_recall": round(len(false) / len(UNRELATED), 3),
        "unrelated_offered_candidates": round(offered / len(UNRELATED), 3),
        "misses": [r for r in rows if r["rank"] is None],
        "false_hits": false, "detail": rows,
        "limits": "small N, facts written by us, database holds only them: "
                  "shows the mechanism across processes, not a benchmark",
    }


def render(rep: dict) -> None:
    """ASCII only: a Windows console (cp1252) must not crash it."""
    s1, s2 = rep["sessions"]
    print("\nDOES A NEW SESSION REMEMBER?  (real MCP server, two processes)")
    print("=" * 64)
    print(f"session 1 (pid {s1['pid']}): stored {s1['stored']}/{rep['n_facts']} facts, "
          "then the process exited")
    print(f"session 2 (pid {s2['pid']}): fresh process, paraphrased questions\n")
    for r in rep["detail"]:
        mark = f"#{r['rank']}" if r["rank"] else "MISS"
        mark += "?" if r.get("low_confidence") else " "
        print(f"  {mark:>4}  {r['question']}")
    print(f"\n  control (stored wording)  hit@1 {rep['control_hit_at_1']:.2f}"
          "   <- persistence across processes")
    print(f"  paraphrased questions     hit@1 {rep['hit_at_1']:.2f}   "
          f"hit@3 {rep['hit_at_3']:.2f}   (N={rep['n_questions']})")
    print(f"    of which confident (not '?')       hit@3 {rep['confident_hit_at_3']:.2f}")
    print(f"  false recall {rep['false_recall']:.2f}  "
          f"(unrelated questions answered CONFIDENTLY, N={rep['n_unrelated']})")
    print(f"  unrelated questions offered flagged candidates: "
          f"{rep['unrelated_offered_candidates']:.2f}  (the model must reject these)")
    for f in rep["false_hits"]:
        print(f"    - {f['question']!r} -> {f['got']!r}")
    print(f"\n  limits: {rep['limits']}\n")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="hc_remembers_") as tmp:
        rep = run(os.path.join(tmp, "demo.db"))
    if "--json" in sys.argv:
        print(json.dumps(rep, ensure_ascii=True, indent=2))
    else:
        render(rep)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
