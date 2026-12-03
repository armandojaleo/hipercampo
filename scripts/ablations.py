"""Isolated ablations of hipercampo's cognitive mechanisms.

Run ``python scripts/ablations.py --check`` to turn measured relationships into a
regression gate, or add ``--json`` for machine-readable output.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hipercampo.support import audit, config  # noqa: E402
from hipercampo.cycle import memory
from hipercampo.cycle.memory import Hipercampo  # noqa: E402
from scripts.calibrate import filler  # noqa: E402
from scripts.stress import CASES, DISTRACTORS  # noqa: E402

CATEGORIES = ("keyword", "typo", "synonym")


def _seed(varied_confidence: bool = True) -> Hipercampo:
    hc = Hipercampo(":memory:", namespace="ablation")
    target_confidence = 0.95 if varied_confidence else 0.5
    distractor_confidence = 0.10 if varied_confidence else 0.5
    for fact, _ in CASES:
        hc.remember(fact, 0.5, target_confidence)
    for distractor in DISTRACTORS:
        hc.remember(distractor, 0.5, distractor_confidence)
    return hc


_RESTATE = ("otra vez hoy", "según el log de hoy", "de nuevo hoy")


def _seed_restated() -> Hipercampo:
    hc = _seed(varied_confidence=True)
    for i, (fact, _) in enumerate(CASES):
        hc.remember(f"{fact} {_RESTATE[i % len(_RESTATE)]}", 0.5, 0.95)
    return hc


def _subjects_in(text: str) -> int:
    """How many different facts/distractors a grouped text holds."""
    return (sum(fact in text for fact, _ in CASES)
            + sum(d in text for d in DISTRACTORS))


def _mrr(hc: Hipercampo, hops: int = 0) -> dict[str, float]:
    """MRR over identical queries; a summary containing the fact counts as a hit."""
    previous_paused = config.paused
    config.paused = lambda: True
    try:
        by_category = {}
        for category in CATEGORIES:
            reciprocal_rank = 0.0
            for fact, queries in CASES:
                hits = hc.recall(queries[category], k=20, hops=hops)
                position = next(
                    (i for i, hit in enumerate(hits) if fact in hit["text"]), None
                )
                if position is not None:
                    reciprocal_rank += 1.0 / (position + 1)
            by_category[category] = reciprocal_rank / len(CASES)
        by_category["global"] = sum(by_category.values()) / len(CATEGORIES)
        return by_category
    finally:
        config.paused = previous_paused


def _surprise_ablation() -> dict:
    variants = {}
    anomaly = "un meteorito de iridio cruzó la estratosfera boreal de mercurio"
    for name, disabled in (("full", False), ("without_surprise", True)):
        hc = Hipercampo(":memory:", namespace=name)
        if disabled:
            hc.surprise.predictable = lambda _score: False
        # Routine is written as the writer would mark it: minor (0.2). The veto
        # only filters that; it must never drop a fact marked as mattering.
        results = [hc.remember(text, 0.2) for text in filler(100)]
        rare = hc.remember(anomaly, 0.8)
        important = [hc.remember(f"decision {i}: {text}", 0.7)
                     for i, text in enumerate(filler(40))]
        variants[name] = {
            "routine_stored": sum(bool(result.get("stored")) for result in results),
            # This compared against "predecible" while the engine says
            # "predictable": it read 0 on every run, a check that could not fail.
            "predictable_rejected": sum(
                result.get("reason") == "predictable" for result in results
            ),
            "rare_stored": bool(rare.get("stored")),
            "important_dropped": sum(not r.get("stored") for r in important),
        }
        hc.close()
    return variants


def run() -> dict:
    previous_audit = audit._ENABLED
    previous_gate = memory.GATE_ENABLED
    previous_autosleep = memory.AUTOSLEEP_EVERY
    audit._ENABLED = False
    memory.GATE_ENABLED = False
    memory.AUTOSLEEP_EVERY = 0
    try:
        confidence_full = _seed(varied_confidence=True)
        confidence_flat = _seed(varied_confidence=False)
        confidence = {
            "full": _mrr(confidence_full),
            "without_confidence": _mrr(confidence_flat),
        }
        confidence_full.close()
        confidence_flat.close()

        propagation_hc = _seed(varied_confidence=True)
        propagation = {
            "full": _mrr(propagation_hc, hops=1),
            "without_propagation": _mrr(propagation_hc, hops=0),
        }
        propagation_hc.close()

        # Each fact is ALSO said again in other words, as a real memory gets
        # it. Consolidation's job is to fold those restatements; its failure is
        # to fold different subjects. The old version of this ablation seeded
        # facts and distractors only, so every group it made mixed a fact with
        # its distractor (20 -> 11 nodes), and MRR "rose" because a group that
        # CONTAINED the fact counted as a hit. It rewarded the defect.
        raw = _seed_restated()
        consolidated = _seed_restated()
        before = len(raw.store.all(only_active=True, own_only=True))
        result = consolidated.consolidate()
        after = sum(
            not row["consolidated"]
            for row in consolidated.store.all(only_active=True, own_only=True)
        )
        groups = [r["text"] for r in consolidated.store.all(only_active=False)
                  if r["kind"] == "semantic"]
        consolidation = {
            "full": {
                "mrr": _mrr(consolidated),
                "active_nodes": after,
                "mixed_groups": sum(_subjects_in(g) > 1 for g in groups),
                **result,
            },
            "without_consolidation": {
                "mrr": _mrr(raw),
                "active_nodes": before,
            },
        }
        raw.close()
        consolidated.close()

        return {
            "surprise": _surprise_ablation(),
            "confidence": confidence,
            "propagation": propagation,
            "consolidation": consolidation,
        }
    finally:
        audit._ENABLED = previous_audit
        memory.GATE_ENABLED = previous_gate
        memory.AUTOSLEEP_EVERY = previous_autosleep


def evaluate(report: dict) -> list[str]:
    failures = []
    surprise = report["surprise"]
    if surprise["full"]["routine_stored"] >= surprise["without_surprise"]["routine_stored"]:
        failures.append("surprise no reduce la corriente predecible")
    if not surprise["full"]["rare_stored"]:
        failures.append("surprise lost the rare anomaly")
    if surprise["full"]["predictable_rejected"] == 0:
        failures.append("surprise rejected nothing as predictable: the filter is idle")
    if surprise["full"]["important_dropped"]:
        failures.append(f"surprise dropped {surprise['full']['important_dropped']} "
                        "facts marked important")
    confidence = report["confidence"]
    if confidence["full"]["global"] < confidence["without_confidence"]["global"] + 0.01:
        failures.append("confidence no aporta al menos 0.01 MRR")
    propagation = report["propagation"]
    propagation_delta = (
        propagation["full"]["global"]
        - propagation["without_propagation"]["global"]
    )
    if abs(propagation_delta) > 0.02:
        failures.append("propagation is no longer neutral on the current benchmark")
    consolidation = report["consolidation"]
    full_nodes = consolidation["full"]["active_nodes"]
    ablated_nodes = consolidation["without_consolidation"]["active_nodes"]
    if full_nodes >= ablated_nodes:
        failures.append("consolidation no reduce nodos activos")
    full_mrr = consolidation["full"]["mrr"]["global"]
    ablated_mrr = consolidation["without_consolidation"]["mrr"]["global"]
    if full_mrr < ablated_mrr - 0.02:
        failures.append("consolidation degrades MRR by more than 0.02")
    if consolidation["full"]["mixed_groups"]:
        failures.append(f"consolidation mixed subjects in "
                        f"{consolidation['full']['mixed_groups']} group(s)")
    return failures


def print_report(report: dict) -> None:
    surprise = report["surprise"]
    print("sorpresa: rutina "
          f"{surprise['without_surprise']['routine_stored']}→"
          f"{surprise['full']['routine_stored']} · "
          f"rechazados={surprise['full']['predictable_rejected']} · "
          f"important dropped={surprise['full']['important_dropped']} · "
          f"anomaly={'yes' if surprise['full']['rare_stored'] else 'NO'}")
    for key, label in (("confidence", "confidence"), ("propagation", "propagation")):
        rows = report[key]
        ablated = next(name for name in rows if name != "full")
        print(f"{label}: MRR {rows[ablated]['global']:.3f}→{rows['full']['global']:.3f}")
    consolidation = report["consolidation"]
    print("consolidation: nodes "
          f"{consolidation['without_consolidation']['active_nodes']}→"
          f"{consolidation['full']['active_nodes']} · MRR "
          f"{consolidation['without_consolidation']['mrr']['global']:.3f}→"
          f"{consolidation['full']['mrr']['global']:.3f} · "
          f"mixed groups={consolidation['full']['mixed_groups']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    report = run()
    failures = evaluate(report) if args.check else []
    if args.json:
        print(json.dumps({**report, "failures": failures}, ensure_ascii=False, indent=2))
    else:
        print_report(report)
        for failure in failures:
            print(f"FAIL: {failure}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
