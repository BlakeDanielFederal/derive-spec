"""Metrics over the submission log, the ledger and the statement docs — the pilot's raw numbers.

Reads ``.derive-spec/log/submissions.jsonl`` (one line per ``derive-spec submit``, including dry runs) and
the append-only ledger (one entry per statement, plus per-bundle retry records):

- ``submissions``: totals, dry-run share, drafted/accepted/rejected, accept rate, finding-code histogram
  (warnings and per-rejected-draft codes included), and the retry distribution (attempts per bundle).
- ``store``: statements by status (per module/fp overall and grand total), live statements by computed
  basis and by priority, how many carry a rule card, judge verdict distribution, review marks, and the review
  queue depth.

Every value comes from derived-spec's own artifacts; ``render_text`` shapes them for a terminal.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from derive_spec.review import review_queue
from derive_spec.store import (
    BASIS_VALUES,
    PRIORITY_VALUES,
    Ledger,
    basis_of,
    load_doc,
    panel_of,
    priority_of,
    referee_of,
    rule_card_of,
)
from derive_spec.workspace import Workspace

VERDICTS = ("supported", "partially_supported", "unsupported", "contradicted")


def compute(ws: Workspace, ledger: Ledger | None = None) -> dict[str, Any]:
    ledger = ledger or Ledger.load(ws)
    return {"submissions": _submissions(ws, ledger), "store": _store(ws, ledger)}


def _submissions(ws: Workspace, ledger: Ledger) -> dict[str, Any]:
    path = Path(ws.state) / "log" / "submissions.jsonl"
    records = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                records.append(json.loads(line))
    dry = sum(1 for r in records if r.get("dry_run"))
    drafted = sum(r.get("drafted", 0) for r in records)
    accepted = sum(len(r.get("accepted", [])) for r in records)
    rejected = sum(len(r.get("rejected", [])) for r in records)
    codes: Counter[str] = Counter()
    for r in records:
        codes.update(r.get("findings", []))
        for rej in r.get("rejected", []):
            codes.update(rej.get("codes", []))
    attempts = Counter(
        int(e["attempts"])
        for e in ledger.entries.values()
        if "id" not in e and isinstance(e.get("attempts"), (int, float))
    )
    retried = {str(n): c for n, c in sorted(attempts.items())}
    return {
        "total": len(records),
        "dry_runs": dry,
        "dry_run_share": round(dry / len(records), 3) if records else 0.0,
        "statements_drafted": drafted,
        "accepted": accepted,
        "rejected": rejected,
        "accept_rate": round(accepted / drafted, 3) if drafted else 0.0,
        "finding_codes": dict(sorted(codes.items())),
        "retry_distribution": retried,
        "bundles_attempted": sum(retried.values()),
    }


def _store(ws: Workspace, ledger: Ledger) -> dict[str, Any]:
    by_places: dict[str, dict[str, int]] = {}
    totals: Counter[str] = Counter()
    verdicts: Counter[str] = Counter()
    reviewed: Counter[str] = Counter()
    quality: Counter[str] = Counter()
    human_quality: Counter[str] = Counter()
    basis: Counter[str] = Counter({value: 0 for value in BASIS_VALUES})
    priority: Counter[str] = Counter({value: 0 for value in PRIORITY_VALUES})
    carded = 0
    examples = 0
    referee: Counter[str] = Counter({v: 0 for v in ("confirmed", "refuted", "wrong-citation", "unrefereed")})
    panel: Counter[str] = Counter({v: 0 for v in ("passed", "failed", "incomplete")})
    docs: dict[tuple[str, str], dict[str, Any]] = {}
    from derive_spec.config import judge_counts_for

    judge_counts = judge_counts_for(ws.root)
    for _sid, entry in ledger.entries.items():
        if "id" not in entry:
            continue  # bundle retry record
        status = entry.get("status", "verified")
        place = f"{entry.get('module', '?')}/{entry.get('feature_package', '?')}"
        totals[status] += 1
        if status in ("verified", "judged", "accepted"):
            basis[basis_of(entry)["value"]] += 1
            priority[priority_of(entry, judge_counts)["value"]] += 1
            carded += bool(rule_card_of(entry))
            key = (entry["module"], entry["feature_package"])
            doc = docs.setdefault(key, load_doc(ws, *key))
            st = next((s for s in doc["statements"] if s["id"] == entry["id"]), None)
            if st is not None:
                current = referee_of(entry, st)
                referee[current["verdict"] if current else "unrefereed"] += 1
                if priority_of(entry, judge_counts)["value"] == "P0":
                    answers = panel_of(entry, st).values()
                    if any(not (a["p0_justified"] and a["faithful"]) for a in answers):
                        panel["failed"] += 1
                    else:
                        panel["passed" if len(answers) == 2 else "incomplete"] += 1
        by_places.setdefault(place, {}).setdefault(status, 0)
        by_places[place][status] += 1
        verdict = (entry.get("judge") or {}).get("verdict")
        if verdict:
            verdicts[verdict] += 1
        review = entry.get("review") or {}
        if review.get("status"):
            reviewed[review["status"]] += 1
        if review.get("quality"):
            human_quality[review["quality"]] += 1
        examples += bool(review.get("example"))
        label = (entry.get("quality") or {}).get("label")
        if label:
            quality[label] += 1
    for verdict in VERDICTS:
        verdicts.setdefault(verdict, 0)
    unjudged = sum(1 for e in ledger.entries.values() if "id" in e and not e.get("judge"))
    queue = review_queue(ws, ledger)
    return {
        "statements": {
            "total": sum(totals.values()),
            "by_status": dict(sorted(totals.items())),
            "by_module": {place: dict(sorted(s.items())) for place, s in sorted(by_places.items())},
            "by_basis": dict(sorted(basis.items())),
            "by_priority": {value: priority[value] for value in PRIORITY_VALUES},
            "with_rule_card": carded,
            "by_referee": dict(referee),
            "p0_panel": dict(panel),
        },
        "judge": {
            "verdicts": dict(sorted(verdicts.items())),
            "unjudged": unjudged,
            "quality": dict(sorted(quality.items())),
        },
        "review": {
            "marks": dict(sorted(reviewed.items())),
            "queue_depth": len(queue),
            "quality_labels": dict(sorted(human_quality.items())),
            "examples": examples,
        },
    }


def render_text(metrics: dict[str, Any]) -> str:
    """Human-facing summary: one block per group, aligned counts, sorted keys (stable diffs)."""
    sub = metrics["submissions"]
    store = metrics["store"]
    lines = [
        "== submissions ==",
        f"submits: {sub['total']} (dry runs: {sub['dry_runs']} = {sub['dry_run_share']:.0%})",
    ]
    lines.append(
        f"statements: drafted {sub['statements_drafted']} | accepted {sub['accepted']} | "
        f"rejected {sub['rejected']} | accept rate {sub['accept_rate']:.0%}"
    )
    lines.append(
        f"bundles attempted: {sub['bundles_attempted']} | retries (attempts:count): "
        f"{_pairs(sub['retry_distribution'])}"
    )
    lines.append(f"finding codes: {_pairs(sub['finding_codes'])}")
    st = store["statements"]
    lines += ["== store ==", f"statements: {st['total']} | by status {_pairs(st['by_status'])}"]
    for place, statuses in st["by_module"].items():
        lines.append(f"  {place}: {_pairs(statuses)}")
    lines.append(f"basis (live statements): {_pairs(st['by_basis'])}")
    lines.append(
        f"priority (live statements): {_pairs(st['by_priority'])} | with a rule card: {st['with_rule_card']}"
    )
    lines.append(
        f"referee (live statements): {_pairs(st['by_referee'])} | P0 panel: {_pairs(st['p0_panel'])}"
    )
    j = store["judge"]
    lines.append(f"judge verdicts: {_pairs(j['verdicts'])}")
    lines.append(f"quality labels (judge): {_pairs(j['quality'])}")
    r = store["review"]
    lines.append(f"review marks: {_pairs(r['marks'])} | queue depth: {r['queue_depth']}")
    lines.append(
        f"quality labels (human): {_pairs(r['quality_labels'])} | examples promoted: {r['examples']}"
    )
    return "\n".join(lines)


def _pairs(counts: dict[str, int]) -> str:
    return ", ".join(f"{k}: {v}" for k, v in counts.items()) if counts else "-"
