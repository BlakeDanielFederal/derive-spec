"""``derive-spec submit --stdin``: the verified intake of drafted statements.

Order: schema → bundle match (E_BUNDLE_STALE) → retry budget (E_RETRY_EXHAUSTED) → per statement:
E_OUT_OF_CONTEXT (evidence within the bundle's coverage) → placement fill + id allocation →
W_EVIDENCE_OVERLAP (deduped per statement pair, with ranges; same-bundle siblings are skipped) →
the core verifier → absence checks (W_ABSENCE_UNPROVEN, W_ABSENCE_UNDECLARED) → W_PRIORITY_MISSING → basis →
store (the draft-only priority and rule card go to the ledger entry, never into the statement).
Returns ``{accepted: [{draft_key, id, warnings, basis, priority}], rejected: [...]}``.

Purpose precedence: the architecture map's curated purpose wins; a drafter-supplied ``package_purpose`` is
used only when the map has none (and then W_PURPOSE_OVERRIDDEN reports it was ignored). Ids are allocated
up front and never reused. ``dry_run=True`` runs every check but writes nothing and burns no retry budget.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Any

from derive_spec import schemas
from derive_spec.archmap import ArchMap
from derive_spec.config import ProjectConfig
from derive_spec.context import CALL_CONFIDENCE_MIN, coverage_contains
from derive_spec.findings import Finding, error, warn
from derive_spec.index import Index
from derive_spec.store import (
    RULE_CARD_FIELDS,
    Ledger,
    load_doc,
    retire_statement,
    upsert_statement,
    validate_doc,
)
from derive_spec.verify import verify_card_literals, verify_document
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


_METHOD_KINDS = {"method", "constructor", "lambda"}
# Draft-only fields: checked and recorded on the ledger by submit, never written into the SpecStatements document.
DRAFT_ONLY = ("draft_key", "absence", "priority", "priority_reason", *RULE_CARD_FIELDS)
_PROHIBITION = re.compile(r"\b(?:SHALL|MUST) NOT\b")


def _cited_methods(
    bundle: dict[str, Any], index: Index, evidence: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[str]]:
    """(bundle methods the evidence cites, Java methods cited from expansions outside the call tree).

    Each evidence range maps to the innermost bundle method containing it, else to the nearest enclosing
    bundle method of the innermost indexed method; evidence outside Java methods maps to nothing.
    """
    by_file: dict[str, list[dict[str, Any]]] = {}
    for m in bundle.get("methods", []):
        by_file.setdefault(m["file"], []).append(m)
    shown = {m["id"]: m for m in bundle.get("methods", [])}
    cited: dict[str, dict[str, Any]] = {}
    off_tree: list[str] = []
    for ev in evidence:
        containing = [
            m
            for m in by_file.get(ev["file"], [])
            if m["start"] <= ev["start_line"] and ev["end_line"] <= m["end"]
        ]
        hit = min(containing, key=lambda m: (m["end"] - m["start"], m["start"]), default=None)
        if hit is None:
            sym = index.innermost(ev["file"], ev["start_line"], ev["end_line"], kinds=_METHOD_KINDS)
            if sym is None or sym.lang != "java":
                continue
            outer = sym
            while outer is not None and outer.id not in shown:
                outer = index.symbol(outer.parent) if outer.parent else None
            if outer is None:
                if sym.id not in off_tree:
                    off_tree.append(sym.id)
                continue
            hit = shown[outer.id]
        cited.setdefault(hit["id"], hit)
    return list(cited.values()), off_tree


def absence_findings(bundle: dict[str, Any], index: Index, st: dict[str, Any], element: str) -> list[Finding]:
    """W_ABSENCE_UNDECLARED for "SHALL NOT"/"MUST NOT" wording without ``absence: true``; for an absence
    claim, W_ABSENCE_UNPROVEN naming each bundle unknown at a cited method or below it in the bundle's call
    tree (callers and sibling branches cannot hide what the cited method does)."""
    findings: list[Finding] = []
    absence = st.get("absence") is True
    if not absence and _PROHIBITION.search(st["requirement"]):
        findings.append(
            warn(
                "W_ABSENCE_UNDECLARED",
                "the requirement says SHALL NOT / MUST NOT but does not set `absence: true`; set it so the claim "
                "is checked against the bundle's unknowns, or reword it as a positive rule",
                element=element,
            )
        )
    if not absence or "unknowns" not in bundle:
        return findings
    cited, _ = _cited_methods(bundle, index, st["evidence"])
    shown = {m["id"] for m in bundle.get("methods", [])}
    callees: dict[str, set[str]] = {}
    for edge in index.edges:
        if (
            edge.kind == "calls"
            and edge.confidence >= CALL_CONFIDENCE_MIN
            and edge.src in shown
            and edge.dst in shown
        ):
            callees.setdefault(edge.src, set()).add(edge.dst)
    below = {m["id"] for m in cited}
    frontier = list(below)
    while frontier:
        for nxt in callees.get(frontier.pop(), ()):
            if nxt not in below:
                below.add(nxt)
                frontier.append(nxt)
    open_unknowns = [u for u in bundle["unknowns"] if u["at"] in below]
    if open_unknowns:
        named = []
        for u in open_unknowns:
            at = u.get("name", u["at"])
            if u["kind"] == "omitted_edge":
                named.append(
                    f"{at} line {u['line']} may call {u.get('target_name', u['target'])} (omitted candidate)"
                )
            else:
                named.append(f"{at} ({u['reason']})")
        findings.append(
            warn(
                "W_ABSENCE_UNPROVEN",
                "the bundle cannot prove this never happens; unknowns below the cited code: "
                + "; ".join(named)
                + ". Restate it as a gap that asks for the decision, or expand and cite what was hidden",
                element=element,
            )
        )
    return findings


def compute_basis(bundle: dict[str, Any], index: Index, evidence: list[dict[str, Any]]) -> dict[str, Any]:
    """The statement's basis, computed from the bundle it was drafted against (never drafter-supplied).

    ``direct``: every cited bundle method has path confidence 1.0. ``inferred``: some cited method rests on an
    uncertain call edge (each edge on its best path is a reason) or was cited from an expansion outside the
    bundle's call tree. ``unmeasured``: the bundle predates unknown tracking (version 2).
    Evidence outside Java methods (constants, XML, properties, views) does not affect the basis.
    """
    if "unknowns" not in bundle:
        return {"value": "unmeasured", "reasons": []}
    cited, off_tree = _cited_methods(bundle, index, evidence)
    reasons: list[dict[str, Any]] = [{"kind": "expansion", "method": sym_id} for sym_id in off_tree]
    seen: set[tuple] = set()
    for method in cited:
        if method.get("path_confidence", 1.0) >= 1.0:
            continue
        for edge in method.get("inferred_via", []):
            key = (edge["src"], edge["dst"], edge.get("line"))
            if key in seen:
                continue
            seen.add(key)
            reasons.append(
                {
                    "kind": "edge",
                    "method": method["id"],
                    "caller": edge["src"],
                    "callee": edge["dst"],
                    "line": edge.get("line"),
                    "candidates": edge.get("candidates"),
                    "confidence": edge["confidence"],
                }
            )
    return {"value": "inferred" if reasons else "direct", "reasons": reasons}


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
    dry_run: bool = False,
) -> dict[str, Any]:
    result = _submit(ws, index, source_root, archmap, submission, config, strict, dry_run)
    log_submission(ws, submission, result, dry_run=dry_run)
    return result


def log_submission(
    ws: Workspace, submission: dict[str, Any], result: dict[str, Any], dry_run: bool = False
) -> None:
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
    if dry_run:
        record["dry_run"] = True
    path = ws.state / "log" / "submissions.jsonl"
    with ws.lock():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def _map_purpose(ws: Workspace, module: str, fp: str) -> str | None:
    """The architecture map's curated purpose for the package, or None when the map has none."""
    from derive_spec.archmap import ArchMapError, load

    try:
        pkg = load(ws.arch_map).feature_package(module, fp)
    except ArchMapError:
        return None
    purpose = pkg.purpose if pkg else None
    return purpose or None


def _overlap_findings(
    ws: Workspace, ledger: Ledger, bundle: dict[str, Any], placement: tuple[str, str], st_full: dict
) -> list[Finding]:
    """One W_EVIDENCE_OVERLAP per overlapping live statement, with both ranges; statements drafted from
    this same bundle are skipped (shared helpers are expected there), and so are message-template files:
    many statements legitimately cite the same `messages.properties` line."""
    from collections import defaultdict

    statements = [e for e in ledger.entries.values() if "id" in e]  # bundle records have no id
    same_bundle = {
        e["id"] for e in statements if bundle.get("bundle_id") and e.get("bundle_id") == bundle["bundle_id"]
    }
    verified = {
        e["id"]
        for e in statements
        if e.get("status") in ("verified", "judged", "accepted")
        and (e.get("module"), e.get("feature_package")) == placement
    }
    overlaps: dict[str, list[str]] = defaultdict(list)
    doc = load_doc(ws, *placement)
    for known in doc["statements"]:
        kid = known["id"]
        if kid not in verified or kid in same_bundle or kid == st_full["id"]:
            continue
        for ev in st_full["evidence"]:
            if ev["file"].endswith(".properties"):
                continue
            for kev in known["evidence"]:
                if (
                    ev["file"] == kev["file"]
                    and kev["end_line"] >= ev["start_line"]
                    and ev["end_line"] >= kev["start_line"]
                ):
                    overlaps[kid].append(
                        f"{ev['file']}:{ev['start_line']}-{ev['end_line']}"
                        f" overlaps {kev['start_line']}-{kev['end_line']}"
                    )
    return [
        warn(
            "W_EVIDENCE_OVERLAP",
            f"evidence overlaps {kid}: {'; '.join(sorted(set(ranges)))}",
            element=st_full["id"],
        )
        for kid, ranges in sorted(overlaps.items())
    ]


def _submit(
    ws: Workspace,
    index: Index,
    source_root,
    archmap: ArchMap | None,
    submission: dict[str, Any],
    config: ProjectConfig,
    strict: bool = True,
    dry_run: bool = False,
) -> dict[str, Any]:
    result: dict[str, Any] = {"ok": False, "accepted": [], "rejected": [], "retired": []}
    if dry_run:
        result["dry_run"] = True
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
    if not dry_run:  # a dry run burns no retry budget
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

    sub_purpose = submission.get("package_purpose")
    dry_seq: dict[str, int] = dict(ledger.next_seq)  # dry-run ids are peeked, never persisted

    def _allocate(prefix: str) -> str:
        if dry_run:
            seq = dry_seq.get(prefix, 0) + 1
            dry_seq[prefix] = seq
            return f"{prefix}-{seq:03d}"
        return ledger.allocate(prefix)

    from derive_spec.store import module_prefix

    for st in submission["statements"]:
        key = st["draft_key"]
        findings: list[Finding] = []
        revise_id = key.removeprefix("revise:") if key.startswith("revise:") else None
        reuse_id: str | None = None
        if not revise_id and ledger.known(key):
            known_id = ledger.known(key)
            entry = ledger.entries.get(known_id)
            live = False
            if entry and "id" in entry:
                known_doc = load_doc(ws, entry["module"], entry["feature_package"])
                live = any(s.get("id") == known_id for s in known_doc["statements"])
            if live:
                result["accepted"].append({"draft_key": key, "id": known_id, "note": "already accepted"})
                continue
            # The mapping outlived its statement (a restore dropped the statement but not the
            # draft-key id): fall through and re-draft at the same id instead of silently
            # "accepting" a statement that is not in the doc.
            reuse_id = known_id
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
            result["rejected"].append({"draft_key": key, "findings": [f.to_dict() for f in findings]})
            continue
        # Purpose: the architecture map wins; a drafter-supplied purpose is only a fallback.
        map_purpose = _map_purpose(ws, *placement)
        if map_purpose:
            purpose = map_purpose
            if sub_purpose and sub_purpose != map_purpose:
                findings.append(
                    warn(
                        "W_PURPOSE_OVERRIDDEN",
                        "package_purpose ignored: the architecture map already defines this package's purpose",
                        element=key,
                    )
                )
        else:
            purpose = sub_purpose or _purpose_for(ws, *placement)
        # A revision (draft_key "revise:<id>") replaces a live statement in place and keeps its id; it may
        # not move the statement to another package (retire it and draft a new one instead).
        target = ledger.entries.get(revise_id) if revise_id else None
        if revise_id:
            problem = None
            if not target or "id" not in target or target.get("status") in ("retired", "rejected"):
                problem = f"revise:{revise_id} names no live statement"
            elif (target["module"], target["feature_package"]) != placement:
                problem = (
                    f"revising {revise_id} would move it from {target['module']}/{target['feature_package']} "
                    f"to {placement[0]}/{placement[1]}; retire it and draft a new statement instead"
                )
            if problem:
                findings.append(error("E_REVISE_TARGET", problem, element=key))
                result["rejected"].append({"draft_key": key, "findings": [f.to_dict() for f in findings]})
                continue
        # Otherwise allocate the id up front — ids are append-only and never reused, even for rejects.
        # A draft key whose mapping outlived its statement re-drafts at its old id (reuse_id).
        new_id = revise_id or reuse_id or _allocate(module_prefix(ws, placement[0]))
        st_full = {  # draft-only fields never reach the SpecStatements document
            **{k: v for k, v in st.items() if k not in DRAFT_ONLY},
            "id": new_id,
            "module": placement[0],
            "feature_package": placement[1],
        }
        findings.extend(_overlap_findings(ws, ledger, bundle, placement, st_full))
        doc = {
            "packages": [
                {
                    "module": placement[0],
                    "feature_package": placement[1],
                    "purpose": purpose,
                }
            ],
            "statements": [st_full],
        }
        # Errors reject the draft; verifier warnings (W_IMPL_DETAIL, W_FLOW_UNPROVEN, W_SCENARIO_SHAPE) are
        # reported with the acceptance so a dry run shows them to the drafter.
        findings.extend(verify_document(doc, index=index, source_root=source_root, archmap=archmap))
        findings.extend(verify_card_literals(st_full, st, index, source_root))
        findings.extend(absence_findings(bundle, index, st, new_id))
        if "priority" not in st:
            findings.append(
                warn(
                    "W_PRIORITY_MISSING",
                    "no priority: set P0 (the system's purpose depends on it, or a wrong result is costly or "
                    "irreversible, with a priority_reason), P2 (display or convenience) or P1",
                    element=new_id,
                )
            )
        if dry_run and not any(f.level == "ERROR" for f in findings):
            # what upsert_statement would enforce: the merged package doc must stay schema-valid
            merged = load_doc(ws, *placement)
            if not any(
                p["module"] == placement[0] and p["feature_package"] == placement[1]
                for p in merged["packages"]
            ):
                merged["packages"].append(
                    {"module": placement[0], "feature_package": placement[1], "purpose": purpose}
                )
            merged["statements"] = [s for s in merged["statements"] if s["id"] != new_id] + [st_full]
            for ptr_msg in validate_doc(merged):
                findings.append(error("E_SCHEMA", ptr_msg, element=key))
        if any(f.level == "ERROR" for f in findings):
            result["rejected"].append({"draft_key": key, "findings": [f.to_dict() for f in findings]})
            continue
        warnings = [f.to_dict() for f in findings if f.level == "WARN"]
        basis = compute_basis(bundle, index, st_full["evidence"])
        priority = (
            {"value": st["priority"], "reason": st.get("priority_reason", ""), "source": "drafted"}
            if "priority" in st
            else None
        )
        rule_card = {k: st[k] for k in RULE_CARD_FIELDS if st.get(k)}
        if dry_run:
            result["accepted"].append(
                {
                    "draft_key": key,
                    "id": new_id,
                    "dry_run": True,
                    "warnings": warnings,
                    "basis": basis["value"],
                    "priority": priority["value"] if priority else "unrated",
                }
            )
            continue
        sid = upsert_statement(
            ws,
            ledger,
            st_full,
            target["draft_key"] if target else key,  # a revision updates the original draft key's statement
            purpose=purpose,
            verifier={"warnings": warnings},
            bundle_id=bundle.get("bundle_id"),
            basis=basis,
            priority=priority,
            rule_card=rule_card,
        )
        result["accepted"].append(
            {
                "draft_key": key,
                "id": sid,
                "warnings": warnings,
                "basis": basis["value"],
                "priority": priority["value"] if priority else "unrated",
            }
        )

    # Every statement the bundle listed needs a decision (keep / retire) or a revise:<id> draft, and a
    # decision should name a listed statement; both are warnings the dry run shows the drafter.
    listed = {s["id"] for s in bundle.get("existing_statements", [])}
    decided = {d["id"] for d in submission.get("decisions", [])}
    revised = {
        st["draft_key"].removeprefix("revise:")
        for st in submission["statements"]
        if st["draft_key"].startswith("revise:")
    }
    submission_findings = []
    missing = sorted(listed - decided - revised)
    if missing:
        submission_findings.append(
            warn(
                "W_DECISION_MISSING",
                f"existing statements without a keep/retire decision: {', '.join(missing)}",
            )
        )
    stray = sorted(decided - listed)
    if stray:
        submission_findings.append(
            warn(
                "W_DECISION_UNKNOWN",
                f"decisions for statements this bundle does not list: {', '.join(stray)}",
            )
        )
    if submission_findings:
        result["findings"] = [*result.get("findings", []), *(f.to_dict() for f in submission_findings)]

    for decision in submission.get("decisions", []):
        if decision["action"] != "retire":
            continue
        if dry_run:
            if decision["id"] in ledger.entries:
                result["retired"].append(decision["id"])
        elif retire_statement(ws, ledger, decision["id"], decision.get("reason", "agent decision")):
            result["retired"].append(decision["id"])

    result["ok"] = bool(result["accepted"] or result["retired"]) and not result["rejected"]
    if strict and result["rejected"]:
        result["ok"] = False
    return result


def _purpose_for(ws: Workspace, module: str, fp: str) -> str:
    purpose = _map_purpose(ws, module, fp)
    if purpose:
        return purpose
    return f"Behavior of the {fp} feature package in the {module} module."
