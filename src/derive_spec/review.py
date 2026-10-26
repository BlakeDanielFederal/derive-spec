"""Human review marks on statements — retire was the only verdict; review adds accepted/needs-edits/rejected.

``set_review`` writes ``entry["review"] = {status, by, note, at}`` on the ledger. A ``rejected`` review
also flips the ledger status to ``rejected`` (the statement is dead); ``accepted`` and ``needs-edits`` keep
the store status (verified/judged) — they record that a human looked at it, for the review queue and metrics.
``review_queue`` lists live statements still lacking a mark: judged-but-unsupported ones, and ones the
quality question labelled an implementation detail or a legacy quirk, come first.

A mark can also carry the reviewer's own quality label (``--quality``), which ``judge --eval`` scores the
judge against, ``--example`` promotes the statement's requirement text into the judge's examples, and
``--priority`` records the person's P0/P1/P2, which wins over the drafted one (the note is its reason).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from derive_spec.judge import QUALITY_LABELS
from derive_spec.store import (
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

REVIEW_STATUSES = ("accepted", "needs-edits", "rejected")
STATUS_FOR_REVIEW = ("verified", "judged")


def set_review(
    ws: Workspace,
    ledger: Ledger,
    statement_id: str,
    status: str,
    by: str,
    note: str = "",
    quality: str | None = None,
    example: bool = False,
    priority: str | None = None,
) -> dict[str, Any]:
    """Record the human's review decision on the ledger entry; returns the updated entry.

    Unknown ids raise ``KeyError``; unknown review statuses or quality labels, and ``example`` without a
    quality label, raise ``ValueError`` (all usage errors). A ``rejected`` verdict also flips the ledger
    status to ``rejected``. A later decision without ``quality`` keeps the earlier label and example flag, and
    one without ``priority`` keeps the earlier priority.
    """
    if status not in REVIEW_STATUSES:
        raise ValueError(f"unknown review status {status!r}; use: {', '.join(REVIEW_STATUSES)}")
    if quality is not None and quality not in QUALITY_LABELS:
        raise ValueError(f"unknown quality label {quality!r}; use: {', '.join(QUALITY_LABELS)}")
    allowed = PRIORITY_VALUES[:-1]  # unrated is what no priority reads as, never a value to set
    if priority is not None and priority not in allowed:
        raise ValueError(f"unknown priority {priority!r}; use: {', '.join(allowed)}")
    with ws.lock():
        entry = ledger.entries.get(statement_id)
        if not entry or "id" not in entry:
            raise KeyError(f"unknown statement id {statement_id!r} in the ledger")
        previous = entry.get("review") or {}
        quality = quality or previous.get("quality")
        priority_reason = note if priority else previous.get("priority_reason", previous.get("note", ""))
        priority = priority or previous.get("priority")
        example = example or (previous.get("example", False) and quality == previous.get("quality"))
        if example and not quality:
            raise ValueError("--example needs a quality label (--quality) to file the example under")
        at = datetime.now(UTC).isoformat(timespec="seconds")
        entry["review"] = {"status": status, "by": by, "note": note, "at": at}
        if quality:
            entry["review"]["quality"] = quality
        if example:
            entry["review"]["example"] = True
        if priority:
            entry["review"]["priority"] = priority
            entry["review"]["priority_reason"] = priority_reason  # the note given with --priority
        if status == "rejected":
            entry["status"] = "rejected"
        entry["updated"] = at
        entry["history"].append(
            {"at": entry["updated"], "status": entry["status"], "by": f"review:{by}", "why": note}
        )
        ledger.save(ws)
        return entry


def dispute_reasons(entry: dict[str, Any], statement: dict[str, Any]) -> list[str]:
    """Why the current referee verdict or P0-panel answers dispute a statement (empty when they do not)."""
    out: list[str] = []
    verdict = referee_of(entry, statement)
    panel = panel_of(entry, statement)
    if verdict and verdict["verdict"] == "refuted":
        out.append(f"referee: refuted — {verdict['reason']}")
    if verdict and verdict["verdict"] == "wrong-citation":
        out.append(f"referee: wrong citation, see {verdict['corrected_location']}")
    for slot, answer in sorted(panel.items()):
        failed = [
            w
            for w, ok in (("not justified", answer["p0_justified"]), ("not faithful", answer["faithful"]))
            if not ok
        ]
        if failed:
            out.append(f"P0 check failed (slot {slot}: {', '.join(failed)})")
    if (verdict and verdict.get("injection_suspected")) or any(
        a.get("injection_suspected") for a in panel.values()
    ):
        out.append("instruction-shaped text suspected")
    return out


def disputed_unresolved(entry: dict[str, Any], statement: dict[str, Any]) -> bool:
    """True when a current referee verdict or panel answer disputes the statement and no person has marked it
    accepted since. "Since" is history order (answers record their history index; timestamps are only
    second-precise), so an acceptance recorded before the dispute never clears it."""
    seqs = []
    verdict = referee_of(entry, statement)
    if verdict and verdict["verdict"] in ("refuted", "wrong-citation"):
        seqs.append(verdict.get("seq", -1))
    for answer in panel_of(entry, statement).values():
        if not (answer["p0_justified"] and answer["faithful"]):
            seqs.append(answer.get("seq", -1))
    if not seqs:
        return False
    mark = entry.get("review") or {}
    reviews = [
        i for i, h in enumerate(entry.get("history", [])) if str(h.get("by", "")).startswith("review:")
    ]
    return not (mark.get("status") == "accepted" and reviews and reviews[-1] > max(seqs))


def review_queue(
    ws: Workspace, ledger: Ledger | None = None, judge_counts: bool = False
) -> list[dict[str, Any]]:
    """Statements awaiting a human decision, most worrying first.

    Each item is ``{id, module, feature_package, title, urgency, priority, rank, basis, reason}``. ``rank``
    orders the queue: 0 = contradicted/unsupported, a legacy quirk, a suspected defect, or a dispute by the
    referee or the P0 panel (refuted, wrong citation, a failed panel answer, suspected injection), 1 = partially
    supported, 2 = implementation detail, 3 = nothing flagged (``urgency`` is ``high`` for ranks 0-2). Within a
    rank, ``priority`` orders P0, P1, P2, then unrated; then ``inferred`` statements come first, while
    ``unmeasured`` and ``direct`` stay in id order, so a re-drafted statement does not sink below older
    unmeasured ones. Statements that carry a review mark are done and never listed.
    """
    ledger = ledger or Ledger.load(ws)
    items: list[dict[str, Any]] = []
    for sid, entry in sorted(ledger.entries.items()):
        if "id" not in entry or entry.get("status") not in STATUS_FOR_REVIEW or entry.get("review"):
            continue
        doc = load_doc(ws, entry["module"], entry["feature_package"])
        statement = next((s for s in doc["statements"] if s["id"] == sid), None)
        if statement is None:
            continue  # retired/rejected body without a review mark: nothing left to decide
        verdict = (entry.get("judge") or {}).get("verdict")
        label = (entry.get("quality") or {}).get("label")
        reasons, rank = [], 3
        if verdict in ("contradicted", "unsupported"):
            reasons.append(f"judge verdict: {verdict}")
            rank = 0
        if label == "legacy_quirk":
            reasons.append(f"quality: {label}")
            rank = 0
        if rule_card_of(entry).get("suspected_defect"):
            reasons.append("suspected defect")
            rank = 0
        for reason in dispute_reasons(entry, statement):  # the referee and P0 panel are advisory: flag only
            reasons.append(reason)
            rank = 0
        judged = (entry.get("judge_priority") or {}).get("label")
        own = priority_of(entry)  # the drafted or person's priority, never the judge's
        if judged and own["value"] != "unrated" and own["value"] != judged:
            reasons.append(f"priority disagreement: {own['source']} {own['value']}, judge {judged}")
            rank = min(rank, 1)
        if verdict == "partially_supported":
            reasons.append(f"judge verdict: {verdict}")
            rank = min(rank, 1)
        if label == "implementation_detail":
            reasons.append(f"quality: {label}")
            rank = min(rank, 2)
        urgency, reason = ("high", "; ".join(reasons)) if reasons else ("normal", "no review mark yet")
        items.append(
            {
                "id": sid,
                "module": entry["module"],
                "feature_package": entry["feature_package"],
                "title": entry.get("summary", ""),
                "urgency": urgency,
                "priority": priority_of(entry, judge_counts)["value"],
                "rank": rank,
                "basis": basis_of(entry)["value"],
                "reason": reason,
            }
        )
    items.sort(
        key=lambda i: (i["rank"], PRIORITY_VALUES.index(i["priority"]), i["basis"] != "inferred", i["id"])
    )
    return items
