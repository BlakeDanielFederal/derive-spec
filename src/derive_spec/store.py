"""Statement store: per-feature-package SpecStatements documents plus the append-only ledger.

Layout (under ``.derive-spec/``):
- ``statements/<module>/<fp>.json``: the schema-shaped documents. Only **approved-or-verified** statements
  live here; drafts pass verification before they land.
- ``ledger.json``: every statement ever seen — id, status history, draft keys, ids per module. Ids are
  append-only and never reused; retired ids stay as tombstones.

All mutations hold ``Workspace.lock()`` and write atomically, so parallel drafters cannot corrupt state.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from derive_spec import schemas
from derive_spec.workspace import Workspace, atomic_write_json, read_json

ID_RE = re.compile(r"^([A-Z]{2,6})-(\d{3,})$")
BASIS_VALUES = ("inferred", "unmeasured", "direct")


def basis_of(entry: dict[str, Any]) -> dict[str, Any]:
    """A ledger entry's computed basis; entries written before basis existed read as ``unmeasured``."""
    return entry.get("basis") or {"value": "unmeasured", "reasons": []}


PRIORITY_VALUES = ("P0", "P1", "P2", "unrated")  # also the review-queue order within a rank
RULE_CARD_FIELDS = ("example", "parameters", "edge_cases", "suspected_defect")


def priority_of(entry: dict[str, Any], judge_counts: bool = False) -> dict[str, Any]:
    """A statement's priority ``{value, reason, source}``: a person's (``review set --priority``) wins over the
    drafted one; with ``judge_counts`` (``judge_priority_counts`` in derive-spec.yaml) the judge's rating fills
    in for statements with neither; anything else, including entries written before priority existed, reads
    as unrated."""
    review = entry.get("review") or {}
    if review.get("priority"):
        reason = review.get("priority_reason", review.get("note", ""))
        return {"value": review["priority"], "reason": reason, "source": "review"}
    if entry.get("priority"):
        return entry["priority"]
    judged = entry.get("judge_priority") or {}
    if judge_counts and judged.get("label"):
        return {
            "value": judged["label"],
            "reason": f"judge {judged.get('model', '')}".strip(),
            "source": "judge",
        }
    return {"value": "unrated", "reason": "", "source": None}


def statement_check(statement: dict[str, Any]) -> str:
    """The fingerprint a referee brief carries: any change to the title, requirement, scenarios or evidence
    ranges makes earlier briefs and their answers stale."""
    body = {
        "title": statement.get("title"),
        "requirement": statement.get("requirement"),
        "scenarios": statement.get("scenarios"),
        "evidence": [
            {k: ev.get(k) for k in ("file", "start_line", "end_line", "symbol")}
            for ev in statement.get("evidence", [])
        ],
    }
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def referee_of(entry: dict[str, Any], statement: dict[str, Any]) -> dict[str, Any] | None:
    """The statement's referee verdict while it is current (its ``check`` matches the statement), else None."""
    verdict = entry.get("referee")
    return verdict if verdict and verdict.get("check") == statement_check(statement) else None


def panel_of(entry: dict[str, Any], statement: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The statement's current P0-panel answers by slot (``"1"``, ``"2"``); stale ones are left out."""
    check = statement_check(statement)
    return {slot: a for slot, a in (entry.get("p0_panel") or {}).items() if a.get("check") == check}


def rule_card_of(entry: dict[str, Any]) -> dict[str, Any]:
    """A statement's rule card (worked example, parameters, edge cases, suspected defect), or ``{}``."""
    return entry.get("rule_card") or {}


STATUSES = {"verified", "judged", "accepted", "rejected", "retired", "stale"}


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass
class LedgerEntry:
    id: str
    module: str
    feature_package: str
    draft_key: str
    status: str = "verified"
    summary: str = ""
    created: str = field(default_factory=_now)
    updated: str = field(default_factory=_now)
    history: list[dict[str, str]] = field(default_factory=list)
    verifier: dict[str, Any] | None = None
    review: dict[str, str] | None = None


@dataclass
class Ledger:
    entries: dict[str, dict[str, Any]] = field(default_factory=dict)
    next_seq: dict[str, int] = field(default_factory=dict)
    draft_keys: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, ws: Workspace) -> Ledger:
        data = read_json(ws.ledger, None)
        if not data:
            return cls()
        return cls(
            entries={k: v for k, v in data.get("entries", {}).items()},
            next_seq={k: int(v) for k, v in data.get("next_seq", {}).items()},
            draft_keys={k: v for k, v in data.get("draft_keys", {}).items()},
        )

    def save(self, ws: Workspace) -> None:
        atomic_write_json(
            ws.ledger, {"entries": self.entries, "next_seq": self.next_seq, "draft_keys": self.draft_keys}
        )

    def allocate(self, prefix: str) -> str:
        seq = self.next_seq.get(prefix, 0) + 1
        self.next_seq[prefix] = seq
        return f"{prefix}-{seq:03d}"

    def known(self, draft_key: str) -> str | None:
        return self.draft_keys.get(draft_key)


def load_doc(ws: Workspace, module: str, fp: str) -> dict[str, Any]:
    path = ws.statements_file(module, fp)
    doc = read_json(path, None)
    if doc is None:
        return {"packages": [], "statements": []}
    return doc


def validate_doc(doc: dict[str, Any]) -> list[str]:
    return [f"{path}: {msg}" for path, msg in schemas.errors(schemas.SPEC_STATEMENTS, doc)]


def register_package(
    doc: dict[str, Any], module: str, fp: str, purpose: str | None, proposed: bool = False
) -> None:
    for pkg in doc["packages"]:
        if pkg["module"] == module and pkg["feature_package"] == fp:
            if purpose and pkg.get("purpose") != purpose:
                pkg["purpose"] = purpose
            return
    pkg: dict[str, Any] = {"module": module, "feature_package": fp, "purpose": purpose or "TBD"}
    if proposed:
        pkg["proposed"] = True
    doc["packages"].append(pkg)


def upsert_statement(
    ws: Workspace,
    ledger: Ledger,
    statement: dict[str, Any],
    draft_key: str,
    status: str = "verified",
    verifier: dict[str, Any] | None = None,
    purpose: str | None = None,
    bundle_id: str | None = None,
    basis: dict[str, Any] | None = None,
    priority: dict[str, Any] | None = None,
    rule_card: dict[str, Any] | None = None,
) -> str:
    """Insert or revise a verified statement. Returns its id (append-only across the workspace).

    ``bundle_id`` records which context bundle produced the statement, so submit can skip
    same-bundle evidence-overlap warnings (shared helpers inside one bundle are expected). ``basis`` is the
    statement's computed basis (see ``submit.compute_basis``); a revision always drops the old one.
    ``priority`` (drafted ``{value, reason, source}``) and ``rule_card`` come from the draft's draft-only fields;
    a revision replaces both with the revising draft's (or removes them) and keeps the replaced ones in
    ``versions``.
    """
    module, fp = statement["module"], statement["feature_package"]
    prefix = module_prefix(ws, module)
    with ws.lock():
        ledger_now = ledger
        existing_id = ledger_now.known(draft_key)
        doc = load_doc(ws, module, fp)
        if not any(p["module"] == module and p["feature_package"] == fp for p in doc["packages"]):
            register_package(doc, module, fp, purpose or _arch_purpose(ws, module, fp))
        replaced: dict[str, Any] | None = None
        if existing_id:
            statement["id"] = existing_id
            for i, old in enumerate(doc["statements"]):
                if old["id"] == existing_id:
                    replaced = old
                    doc["statements"][i] = statement
                    break
            else:
                doc["statements"].append(statement)
            sid = existing_id
        else:
            # A caller-allocated id (submit allocates up front so verifies see the real id) wins;
            # otherwise allocate here. Ids are append-only either way.
            preallocated = ID_RE.match(statement.get("id", ""))
            sid = preallocated.group(0) if preallocated else ledger_now.allocate(prefix)
            statement["id"] = sid
            doc["statements"].append(statement)
            ledger_now.draft_keys[draft_key] = sid

        entry = ledger_now.entries.get(sid) or {
            "id": sid,
            "module": module,
            "feature_package": fp,
            "draft_key": draft_key,
            "created": _now(),
            "history": [],
        }
        # A revision invalidates what was said about the old text: the judge's verdict, its quality label and
        # priority, the referee's verdict, the P0 panel's answers and any human review mark are cleared (and
        # named in the history entry).
        cleared = []
        for k in (
            ("judge", "quality", "review", "referee", "p0_panel", "judge_priority") if existing_id else ()
        ):
            old = entry.pop(k, None)
            if old is not None:
                cleared.append(k)
                if k == "review" and old.get("priority"):
                    cleared.append("review priority")  # a person's priority goes with their mark
        entry.pop("basis", None)  # computed from the new evidence and bundle, never carried over
        if basis is not None:
            entry["basis"] = basis
        if replaced is not None:  # nothing a revision drops is lost: earlier versions stay in the ledger
            entry.setdefault("versions", []).append(
                {
                    "at": _now(),
                    "title": replaced["title"],
                    "requirement": replaced["requirement"],
                    "scenarios": replaced["scenarios"],
                    "gaps": replaced.get("gaps", []),
                    **({"priority": entry["priority"]} if entry.get("priority") else {}),
                    **({"rule_card": entry["rule_card"]} if entry.get("rule_card") else {}),
                }
            )
        for key, value in (("priority", priority), ("rule_card", rule_card)):
            entry.pop(key, None)  # drafter-supplied: the new draft's values, never carried over
            if value:
                entry[key] = value
        entry.update({"status": status, "summary": statement.get("title", ""), "updated": _now()})
        if verifier is not None:
            entry["verifier"] = verifier
        if bundle_id:
            entry["bundle_id"] = bundle_id
        event = {"at": entry["updated"], "status": status, "by": "revise" if existing_id else "verify"}
        if cleared:
            event["cleared"] = cleared
        entry["history"].append(event)
        ledger_now.entries[sid] = entry

        doc["statements"].sort(key=lambda s: s["id"])
        errs = validate_doc(doc)
        if errs:
            raise ValueError("produced an invalid SpecStatements document: " + "; ".join(errs[:3]))
        atomic_write_json(ws.statements_file(module, fp), doc)
        ledger_now.save(ws)
    return sid


def retire_statement(ws: Workspace, ledger: Ledger, statement_id: str, reason: str) -> bool:
    """Tombstone an id: remove the statement from its doc but keep the ledger entry + id reservation."""
    with ws.lock():
        entry = ledger.entries.get(statement_id)
        if not entry:
            return False
        doc = load_doc(ws, entry["module"], entry["feature_package"])
        doc["statements"] = [s for s in doc["statements"] if s["id"] != statement_id]
        atomic_write_json(ws.statements_file(entry["module"], entry["feature_package"]), doc)
        entry["status"] = "retired"
        entry["updated"] = _now()
        entry["history"].append({"at": entry["updated"], "status": "retired", "by": "review", "why": reason})
        ledger.save(ws)
    return True


def _arch_purpose(ws: Workspace, module: str, fp: str) -> str | None:
    from derive_spec.archmap import ArchMapError, load

    try:
        pkg = load(ws.arch_map).feature_package(module, fp)
    except ArchMapError:
        return None
    return pkg.purpose if pkg else None


def statements_in(ws: Workspace, module: str, fp: str) -> list[dict[str, Any]]:
    return load_doc(ws, module, fp)["statements"]


def module_prefix(ws: Workspace, module: str) -> str:
    """Id prefix for a module: architecture map if present, else the uppercase-default."""
    from derive_spec.archmap import ArchMapError, load

    try:
        return load(ws.arch_map).prefix_for(module)
    except (ArchMapError, KeyError):
        letters = re.sub(r"[^a-z]", "", module.lower()).upper()
        return (letters[:3] if len(letters) >= 2 else (letters + "XX"))[:6]
