"""Human review marks on statements — retire was the only verdict; review adds accepted/needs-edits/rejected.

``set_review`` writes ``entry["review"] = {status, by, note, at}`` on the ledger. A ``rejected`` review
also flips the ledger status to ``rejected`` (the statement is dead); ``accepted`` and ``needs-edits`` keep
the store status (verified/judged) — they record that a human looked at it, for the review queue and metrics.
``review_queue`` lists live statements still lacking a mark, judged-but-unsupported ones first.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from derive_spec.store import Ledger, load_doc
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
) -> dict[str, Any]:
    """Record the human's review decision on the ledger entry; returns the updated entry.

    Unknown ids raise ``KeyError``; unknown review statuses raise ``ValueError`` (both are usage errors).
    A ``rejected`` verdict also flips the ledger status to ``rejected``.
    """
    if status not in REVIEW_STATUSES:
        raise ValueError(f"unknown review status {status!r}; use: {', '.join(REVIEW_STATUSES)}")
    with ws.lock():
        entry = ledger.entries.get(statement_id)
        if not entry or "id" not in entry:
            raise KeyError(f"unknown statement id {statement_id!r} in the ledger")
        at = datetime.now(UTC).isoformat(timespec="seconds")
        entry["review"] = {"status": status, "by": by, "note": note, "at": at}
        if status == "rejected":
            entry["status"] = "rejected"
        entry["updated"] = at
        entry["history"].append(
            {"at": entry["updated"], "status": entry["status"], "by": f"review:{by}", "why": note}
        )
        ledger.save(ws)
        return entry


def review_queue(ws: Workspace, ledger: Ledger | None = None) -> list[dict[str, Any]]:
    """Statements awaiting a human decision, unsupported ones first.

    Each item is ``{id, module, feature_package, title, priority, reason}``; ``high`` means the judge said
    the code does not (fully) support the claim or outright contradicts it. Statements that carry a review
    mark are done and never listed.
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
        judge = entry.get("judge") or {}
        verdict = judge.get("verdict")
        if verdict and verdict != "supported":
            priority, reason = "high", f"judge verdict: {verdict}"
        else:
            priority, reason = "normal", "no review mark yet"
        items.append(
            {
                "id": sid,
                "module": entry["module"],
                "feature_package": entry["feature_package"],
                "title": entry.get("summary", ""),
                "priority": priority,
                "reason": reason,
            }
        )
    items.sort(key=lambda i: (0 if i["priority"] == "high" else 1, i["id"]))
    return items
