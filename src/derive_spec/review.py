"""Human review marks on statements — retire was the only verdict; review adds accepted/needs-edits/rejected.

``set_review`` writes ``entry["review"] = {status, by, note, at}`` on the ledger. A ``rejected`` review
also flips the ledger status to ``rejected`` (the statement is dead); ``accepted`` and ``needs-edits`` keep
the store status (verified/judged) — they record that a human looked at it, for the review queue and metrics.
``review_queue`` lists live statements still lacking a mark: judged-but-unsupported ones, and ones the
quality question labelled an implementation detail or a legacy quirk, come first.

A mark can also carry the reviewer's own quality label (``--quality``), which ``judge --eval`` scores the
judge against, and ``--example`` promotes the statement's requirement text into the judge's examples.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from derive_spec.judge import QUALITY_LABELS
from derive_spec.store import Ledger, basis_of, load_doc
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
) -> dict[str, Any]:
    """Record the human's review decision on the ledger entry; returns the updated entry.

    Unknown ids raise ``KeyError``; unknown review statuses or quality labels, and ``example`` without a
    quality label, raise ``ValueError`` (all usage errors). A ``rejected`` verdict also flips the ledger
    status to ``rejected``. A later decision without ``quality`` keeps the earlier label and example flag.
    """
    if status not in REVIEW_STATUSES:
        raise ValueError(f"unknown review status {status!r}; use: {', '.join(REVIEW_STATUSES)}")
    if quality is not None and quality not in QUALITY_LABELS:
        raise ValueError(f"unknown quality label {quality!r}; use: {', '.join(QUALITY_LABELS)}")
    with ws.lock():
        entry = ledger.entries.get(statement_id)
        if not entry or "id" not in entry:
            raise KeyError(f"unknown statement id {statement_id!r} in the ledger")
        previous = entry.get("review") or {}
        quality = quality or previous.get("quality")
        example = example or (previous.get("example", False) and quality == previous.get("quality"))
        if example and not quality:
            raise ValueError("--example needs a quality label (--quality) to file the example under")
        at = datetime.now(UTC).isoformat(timespec="seconds")
        entry["review"] = {"status": status, "by": by, "note": note, "at": at}
        if quality:
            entry["review"]["quality"] = quality
        if example:
            entry["review"]["example"] = True
        if status == "rejected":
            entry["status"] = "rejected"
        entry["updated"] = at
        entry["history"].append(
            {"at": entry["updated"], "status": entry["status"], "by": f"review:{by}", "why": note}
        )
        ledger.save(ws)
        return entry


def review_queue(ws: Workspace, ledger: Ledger | None = None) -> list[dict[str, Any]]:
    """Statements awaiting a human decision, most worrying first.

    Each item is ``{id, module, feature_package, title, priority, rank, reason}``. ``rank`` orders the queue:
    0 = contradicted/unsupported or a legacy quirk, 1 = partially supported, 2 = implementation detail,
    3 = nothing flagged (``priority`` is ``high`` for ranks 0-2). Within a rank, ``inferred`` statements come
    first; ``unmeasured`` and ``direct`` stay in id order, so a re-drafted statement does not sink below older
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
        if verdict == "partially_supported":
            reasons.append(f"judge verdict: {verdict}")
            rank = min(rank, 1)
        if label == "implementation_detail":
            reasons.append(f"quality: {label}")
            rank = min(rank, 2)
        priority, reason = ("high", "; ".join(reasons)) if reasons else ("normal", "no review mark yet")
        items.append(
            {
                "id": sid,
                "module": entry["module"],
                "feature_package": entry["feature_package"],
                "title": entry.get("summary", ""),
                "priority": priority,
                "rank": rank,
                "basis": basis_of(entry)["value"],
                "reason": reason,
            }
        )
    items.sort(key=lambda i: (i["rank"], i["basis"] != "inferred", i["id"]))
    return items
