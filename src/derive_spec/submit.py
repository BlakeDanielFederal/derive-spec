"""``derive-spec submit --stdin``: the verified intake of drafted statements.

Order: schema → bundle match (E_BUNDLE_STALE) → retry budget (E_RETRY_EXHAUSTED) → per statement:
E_OUT_OF_CONTEXT (evidence within the bundle's coverage) → placement fill + id allocation →
W_EVIDENCE_OVERLAP → the core verifier → store. Returns ``{accepted: [{draft_key, id}], rejected: [...]}``.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from derive_spec import schemas
from derive_spec.archmap import ArchMap
from derive_spec.config import ProjectConfig
from derive_spec.context import coverage_contains
from derive_spec.findings import Finding, error, warn
from derive_spec.index import Index
from derive_spec.store import Ledger, load_doc, retire_statement, upsert_statement
from derive_spec.verify import verify_document
from derive_spec.workspace import Workspace, read_json


def _bundle(ws: Workspace, bundle_id: str) -> dict[str, Any]:
    bundle = read_json(ws.bundles_dir / f"{bundle_id}.json", None)
    if bundle is None:
        raise KeyError(f"unknown bundle_id {bundle_id!r}; build one with `derive-spec context build`")
    return bundle


def placement_for(bundle: dict[str, Any], index: Index, st: dict[str, Any]) -> tuple[str, str] | None:
    """module/fp from the assignment of the method that holds the primary evidence, then the class,
    then the entry point."""
    ev0 = st["evidence"][0]
    owner = index.innermost(ev0["file"], ev0["start_line"], ev0["end_line"])
    chain = []
    while owner is not None:
        chain.append(owner.id)
        owner = index.symbol(owner.parent) if owner.parent else None
    chain.append(bundle["entry"]["id"])  # the entry point's own assignment ends the chain
    assignments = _assignment_index(bundle)
    for key in chain:
        hit = assignments.get(key)
        if hit:
            return hit["module"], hit["feature_package"]
    return None


def _assignment_index(bundle: dict[str, Any]) -> dict[str, dict[str, str]]:
    assign = bundle.get("assignments") or {}
    if bundle.get("module") and bundle.get("feature_package"):
        assign.setdefault(
            bundle["entry"]["id"], {"module": bundle["module"], "feature_package": bundle["feature_package"]}
        )
    return assign


def submit(
    ws: Workspace,
    index: Index,
    source_root,
    archmap: ArchMap | None,
    submission: dict[str, Any],
    config: ProjectConfig,
    strict: bool = True,
) -> dict[str, Any]:
    result = _submit(ws, index, source_root, archmap, submission, config, strict)
    log_submission(ws, submission, result)
    return result


def log_submission(ws: Workspace, submission: dict[str, Any], result: dict[str, Any]) -> None:
    """Append one line per submit to ``.derive-spec/log/submissions.jsonl`` (attempt history for metrics)."""
    bundle_id = submission.get("bundle_id") if isinstance(submission, dict) else None
    bundle = read_json(ws.bundles_dir / f"{bundle_id}.json", None) if isinstance(bundle_id, str) else None
    record = {
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "bundle_id": bundle_id,
        "entry": (bundle or {}).get("entry", {}).get("id"),
        "drafted": len(submission.get("statements", [])) if isinstance(submission, dict) else 0,
        "accepted": [a["id"] for a in result["accepted"]],
        "rejected": [
            {"draft_key": r["draft_key"], "codes": sorted({f["code"] for f in r["findings"]})}
            for r in result["rejected"]
        ],
        "retired": result["retired"],
        "findings": sorted({f["code"] for f in result.get("findings", [])}),
    }
    path = ws.state / "log" / "submissions.jsonl"
    with ws.lock():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def _submit(
    ws: Workspace,
    index: Index,
    source_root,
    archmap: ArchMap | None,
    submission: dict[str, Any],
    config: ProjectConfig,
    strict: bool = True,
) -> dict[str, Any]:
    result: dict[str, Any] = {"ok": False, "accepted": [], "rejected": [], "retired": []}
    schema_errors = schemas.errors(schemas.DRAFT_SUBMISSION, submission)
    if schema_errors:
        result["findings"] = [error("E_SCHEMA", msg, pointer=ptr).to_dict() for ptr, msg in schema_errors]
        return result

    bundle_id = submission["bundle_id"]
    try:
        bundle = _bundle(ws, bundle_id)
    except KeyError as exc:
        result["findings"] = [error("E_BUNDLE_UNKNOWN", str(exc)).to_dict()]
        return result

    ledger = Ledger.load(ws)
    rec = ledger.entries.get(bundle_id, {"attempts": 0})
    if rec.get("attempts", 0) >= config.max_retries + 1:
        result["findings"] = [
            error(
                "E_RETRY_EXHAUSTED",
                f"bundle {bundle_id} used {rec['attempts']} attempts (cap {config.max_retries + 1}); "
                "escalate to a human",
            ).to_dict()
        ]
        return result
    rec["attempts"] = rec.get("attempts", 0) + 1
    ledger.entries[bundle_id] = rec
    ledger.save(ws)

    if index.cpg_id and bundle.get("cpg_id") and index.cpg_id != bundle["cpg_id"]:
        result["findings"] = [
            error(
                "E_BUNDLE_STALE",
                f"bundle was built against cpg {bundle['cpg_id']}, index is {index.cpg_id}; rebuild the bundle",
            ).to_dict()
        ]
        return result

    purpose = submission.get("package_purpose")
    for st in submission["statements"]:
        key = st["draft_key"]
        findings: list[Finding] = []
        if ledger.known(key):
            result["accepted"].append({"draft_key": key, "id": ledger.known(key), "note": "already accepted"})
            continue
        for ev in st["evidence"]:
            if not coverage_contains(bundle, ev["file"], ev["start_line"], ev["end_line"]):
                findings.append(
                    error(
                        "E_OUT_OF_CONTEXT",
                        f"{ev['file']}:{ev['start_line']}-{ev['end_line']} is outside the bundle's coverage",
                        element=key,
                        path=ev["file"],
                    )
                )
        placement = placement_for(bundle, index, {"evidence": st["evidence"]})
        if placement is None:
            findings.append(
                error(
                    "E_PLACEMENT", "no assignment found for the cited method or the entry point", element=key
                )
            )
            continue
        # Allocate the id up front — ids are append-only and never reused, even for rejects.
        from derive_spec.store import module_prefix

        allocated = key if key.startswith("revise:") and ledger.draft_keys.get(key) else None
        new_id = allocated or ledger.allocate(module_prefix(ws, placement[0]))
        st_full = {
            **{k: v for k, v in st.items() if k != "draft_key"},
            "id": new_id,
            "module": placement[0],
            "feature_package": placement[1],
        }
        # evidence overlap with verified statements in the same package
        existing = ledger.entries
        for ent in existing.values():
            if ent.get("status") != "verified" or (ent["module"], ent["feature_package"]) != placement:
                continue
            doc = load_doc(ws, ent["module"], ent["feature_package"])
            for known in doc["statements"]:
                for known_ev in known["evidence"]:
                    for ev in st_full["evidence"]:
                        if (
                            ev["file"] == known_ev["file"]
                            and known_ev["end_line"] >= ev["start_line"]
                            and ev["end_line"] >= known_ev["start_line"]
                        ):
                            findings.append(
                                warn(
                                    "W_EVIDENCE_OVERLAP",
                                    f"evidence overlaps {known['id']} ({ev['file']} lines)",
                                    element=key,
                                )
                            )
        doc = {
            "packages": [
                {
                    "module": placement[0],
                    "feature_package": placement[1],
                    "purpose": purpose or _purpose_for(ws, *placement),
                }
            ],
            "statements": [st_full],
        }
        findings.extend(
            x
            for x in verify_document(doc, index=index, source_root=source_root, archmap=archmap)
            if x.level in ("ERROR",)
        )
        if any(f.level == "ERROR" for f in findings):
            result["rejected"].append({"draft_key": key, "findings": [f.to_dict() for f in findings]})
            continue
        sid = upsert_statement(
            ws,
            ledger,
            st_full,
            key,
            purpose=doc["packages"][0]["purpose"],
            verifier={"warnings": [f.to_dict() for f in findings if f.level == "WARN"]},
        )
        result["accepted"].append(
            {
                "draft_key": key,
                "id": sid,
                **({"warnings": [f.to_dict() for f in findings if f.level == "WARN"]} if findings else {}),
            }
        )

    for decision in submission.get("decisions", []):
        if decision["action"] == "retire" and retire_statement(
            ws, ledger, decision["id"], decision.get("reason", "agent decision")
        ):
            result["retired"].append(decision["id"])

    result["ok"] = bool(result["accepted"] or result["retired"]) and not result["rejected"]
    if strict and result["rejected"]:
        result["ok"] = False
    return result


def _purpose_for(ws: Workspace, module: str, fp: str) -> str:
    from derive_spec.archmap import ArchMapError, load

    try:
        pkg = load(ws.arch_map).feature_package(module, fp)
        purpose = pkg.purpose if pkg else None
        if purpose:
            return purpose
    except ArchMapError:
        pass
    return f"Behavior of the {fp} feature package in the {module} module."
