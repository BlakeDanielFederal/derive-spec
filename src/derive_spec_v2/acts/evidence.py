"""Evidence about a rule from running its act on legacy alone (D10–D13).

``ds2 acts record`` validates what the generated harness printed and appends it
to the run's evidence store; ``ds2 acts status`` reports it per rule. ds2 never
runs the harness, starts legacy, or edits legacy files. Evidence counts only
while it matches the rule's current scenario hash and current act hash.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from derive_spec_v2.acts import ACTS_FILENAME, act_hash, acts_path, load_acts, read_acts_file
from derive_spec_v2.findings import Finding, error, warning
from derive_spec_v2.models.disposition import UnreadableStoreError
from derive_spec_v2.models.evidence import (
    FLAGGED,
    KINDS,
    RESULTS,
    EvidenceRecord,
    append_evidence,
    evidence_path,
    latest_evidence,
    load_evidence,
)
from derive_spec_v2.models.handoff import is_handed_off, resolve_run_dir
from derive_spec_v2.models.rules import RuleCatalog
from derive_spec_v2.models.state import RunStateDoc
from derive_spec_v2.reconcile import catalog_scenario, citation_ranges
from derive_spec_v2.state import STATE_DIRNAME, STATE_FILENAME
from derive_spec_v2.textio import one_line

ANALYSIS_SUBDIR = "analysis"
RULES_RESULT_FILENAME = "rules_result.json"
PARITY_DIRNAME = "parity"
MAX_REASON = 600


@dataclass
class EvidenceContext:
    """What evidence commands need of a run: its keys with their current scenarios
    and current acts. A run never handed off reads its catalog and ``analysis/acts.json``;
    a handed-off run reads the target's reconciled keys and each port change's
    ``parity/acts.json`` (the operator's copy)."""

    output_dir: Path
    state: RunStateDoc
    scenarios: dict[str, dict[str, Any]]  # key -> scenario (hash, citation, alsoCited)
    acts: dict[str, dict[str, Any]]  # key -> the current stored entry
    changes: dict[str, list[str]] = field(default_factory=dict)  # change id -> its keys
    handed_off: bool = False
    has_acts_store: bool = False

    @property
    def legacy_root(self) -> Path:
        return Path(self.state.source)


def load_context(path: Path) -> tuple[EvidenceContext | None, list[Finding]]:
    """The evidence context for a run directory or its handed-off target."""
    from derive_spec_v2.group import partial_finding

    run_dir, findings = resolve_run_dir(path)
    if run_dir is None:
        return None, findings
    try:
        state = RunStateDoc.model_validate_json(
            (run_dir / STATE_DIRNAME / STATE_FILENAME).read_text(encoding="utf-8")
        )
        catalog = RuleCatalog.model_validate_json(
            (run_dir / ANALYSIS_SUBDIR / RULES_RESULT_FILENAME).read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as exc:
        return None, [error("E_CONFIG", f"evidence needs a run with a catalog: {exc}", where=str(run_dir))]
    if (partial := partial_finding(catalog, run_dir)) is not None:
        return None, [partial]
    if is_handed_off(run_dir):
        return _handed_off_context(run_dir, state, path if run_dir != path else None)
    try:
        store = load_acts(run_dir)
    except ValueError as exc:
        return None, [error("E_CONFIG", str(exc), where=str(run_dir))]
    scenarios = {rule.ruleId: catalog_scenario(rule) for rule in catalog.confirmed if rule.ruleId}
    changes = {
        change.changeId: [key for key in change.ruleIds if key in scenarios]
        for change in state.propose.changes
        if change.status == "gate-passed"
    }
    return EvidenceContext(
        output_dir=run_dir,
        state=state,
        scenarios=scenarios,
        acts=dict(store.acts) if store else {},
        changes=changes,
        has_acts_store=store is not None,
    ), []


def _handed_off_context(
    run_dir: Path, state: RunStateDoc, target: Path | None
) -> tuple[EvidenceContext | None, list[Finding]]:
    from derive_spec_v2.parity import load_run, parity_set

    ctx, findings = load_run(run_dir)
    if ctx is None:
        return None, findings
    ctx.target = target
    pset, findings = parity_set(ctx)
    if pset is None or pset.reconciliation is None:
        return None, findings or [
            error("E_CONFIG", "the handed-off run cannot be reconciled", where=str(run_dir))
        ]
    scenarios: dict[str, dict[str, Any]] = {}
    acts: dict[str, dict[str, Any]] = {}
    changes: dict[str, list[str]] = {}
    found_store = False
    for change in pset.reconciliation.changes:
        keys = pset.scenarios.get(change.change_id)
        if keys is None:
            continue
        changes[change.change_id] = list(keys)
        scenarios.update(keys)
        try:
            store = read_acts_file(change.directory / PARITY_DIRNAME / ACTS_FILENAME)
        except ValueError as exc:
            return None, [error("E_CONFIG", str(exc), where=str(change.directory))]
        if store is not None:
            found_store = True
            acts.update({key: entry for key, entry in store.acts.items() if key in keys})
    return EvidenceContext(
        output_dir=run_dir,
        state=state,
        scenarios=scenarios,
        acts=acts,
        changes=changes,
        handed_off=True,
        has_acts_store=found_store,
    ), []


# ---------------------------------------------------------------------------
# record


def _coverage(scenario: dict[str, Any], executed: Any, root: Path) -> tuple[str, int, int, str] | None:
    """(reached | missed, cited lines executed, lines in the cited range, reason), or
    None when ``executed`` is not ``{file: [line numbers]}``. The rule's citation
    decides; lines in its other sightings are counted in the reason only (D10)."""
    if not isinstance(executed, dict):
        return None
    ran: dict[str, set[int]] = {}
    for name, numbers in executed.items():
        if not isinstance(numbers, list) or not all(
            isinstance(n, int) and not isinstance(n, bool) for n in numbers
        ):
            return None
        ran.setdefault(Path(str(name)).as_posix(), set()).update(numbers)

    def hits(citation: str) -> tuple[int, int]:
        hit = size = 0
        for path, start, end in citation_ranges(citation, root):
            size += end - start + 1
            hit += sum(1 for line in ran.get(path, ()) if start <= line <= end)
        return hit, size

    hit, size = hits(str(scenario.get("citation", "")))
    elsewhere = sum(hits(str(other))[0] for other in scenario.get("alsoCited") or [])
    reason = f"{hit} of {size} cited line(s) executed"
    if elsewhere:
        reason += f"; {elsewhere} line(s) in other sightings"
    return ("reached" if hit else "missed"), hit, size, reason


def record_evidence(ctx: EvidenceContext, text: str) -> tuple[int, list[Finding]]:
    """Validate and append harness evidence. Returns (recorded, findings)."""
    try:
        load_evidence(ctx.output_dir)  # a store it cannot read is refused before anything else
    except UnreadableStoreError as exc:
        return 0, [exc.finding]
    try:
        payload = json.loads(text)
    except ValueError as exc:
        return 0, [error("E_ACTS_VOCAB", f"evidence input is not JSON: {exc}")]
    entries = payload.get("evidence") if isinstance(payload, dict) else None
    if not isinstance(entries, list):
        return 0, [error("E_ACTS_VOCAB", 'evidence input must be {"evidence": [...]}')]
    findings: list[Finding] = []
    records: list[EvidenceRecord] = []
    for entry in entries:
        if not isinstance(entry, dict):
            findings.append(error("E_ACTS_VOCAB", "each evidence entry must be an object"))
            continue
        key, kind = str(entry.get("key", "")), str(entry.get("kind", ""))
        scenario = ctx.scenarios.get(key)
        if scenario is None:
            findings.append(error("E_ACTS_UNKNOWN", f"this run has no rule or key '{key}'", element=key))
            continue
        if kind not in KINDS:
            findings.append(
                error("E_ACTS_VOCAB", f"kind '{kind}' is not one of {', '.join(KINDS)}", element=key)
            )
            continue
        hit = lines = None
        reason = one_line(entry.get("reason", "") or "", MAX_REASON)
        if kind == "coverage":
            judged = _coverage(scenario, entry.get("executed"), ctx.legacy_root)
            if judged is None:
                findings.append(
                    error(
                        "E_ACTS_VOCAB",
                        "a coverage entry carries `executed`: {file: [line numbers]}",
                        element=key,
                    )
                )
                continue
            result, hit, lines, reason = judged
        else:
            result = str(entry.get("result", ""))
            if result not in RESULTS[kind]:
                findings.append(
                    error(
                        "E_ACTS_VOCAB",
                        f"'{result}' is not a {kind} result ({', '.join(RESULTS[kind])})",
                        element=key,
                    )
                )
                continue
        echoed_scenario = str(entry.get("scenarioHash") or "")
        echoed_act = str(entry.get("actHash") or "")
        if echoed_scenario != scenario.get("hash", "") or echoed_act != act_hash(ctx.acts.get(key)):
            findings.append(
                warning(
                    "W_EVIDENCE_STALE",
                    f"the {kind} evidence for {key} witnessed a scenario or an act that has since "
                    "changed; it is recorded but does not count — run the harness again",
                    element=key,
                )
            )
        cases = entry.get("cases") if kind == "legacy" and isinstance(entry.get("cases"), list) else []
        records.append(
            EvidenceRecord(
                key=key,
                kind=kind,
                result=result,
                reason=reason,
                scenarioHash=echoed_scenario,
                actHash=echoed_act,
                hit=hit,
                lines=lines,
                cases=[
                    {
                        "id": one_line(case.get("id", ""), 80),
                        "result": one_line(case.get("result", ""), 20),
                        "reason": one_line(case.get("reason", "") or "", MAX_REASON),
                    }
                    for case in cases
                    if isinstance(case, dict)
                ],
                runId=one_line(entry.get("runId", ""), 80),
                date=one_line(entry.get("date", ""), 40),
            )
        )
    if records:
        try:
            append_evidence(ctx.output_dir, records)
        except UnreadableStoreError as exc:  # became unreadable since the check: still nothing written
            return 0, [exc.finding]
    return len(records), findings


# ---------------------------------------------------------------------------
# status


@dataclass
class RuleEvidence:
    key: str
    act: str  # drafted | hand | none
    has_mutation: bool
    results: dict[str, EvidenceRecord] = field(default_factory=dict)  # kind -> the CURRENT record
    stale: list[str] = field(default_factory=list)  # kinds whose newest record no longer counts

    def result(self, kind: str) -> str | None:
        record = self.results.get(kind)
        return record.result if record else None


def rule_evidence(ctx: EvidenceContext) -> list[RuleEvidence]:
    """Per key: its act and its current evidence (D12). Raises ``UnreadableStoreError``
    for an evidence store that cannot be read — never reported as "no evidence"."""
    latest = latest_evidence(load_evidence(ctx.output_dir))
    rows: list[RuleEvidence] = []
    for key, scenario in ctx.scenarios.items():
        entry = ctx.acts.get(key)
        kind_of_act = "drafted" if entry and entry.get("steps") else ("hand" if entry else "none")
        row = RuleEvidence(key=key, act=kind_of_act, has_mutation=bool(entry and entry.get("mutation")))
        current_act = act_hash(entry)
        for kind in KINDS:
            record = latest.get((key, kind))
            if record is None:
                continue
            if record.scenarioHash == scenario.get("hash", "") and record.actHash == current_act:
                row.results[kind] = record
            else:
                row.stale.append(kind)
        rows.append(row)
    return rows


def evidence_totals(rows: list[RuleEvidence]) -> dict[str, Any]:
    totals: dict[str, Any] = {
        "rules": len(rows),
        "acts": {name: sum(1 for row in rows if row.act == name) for name in ("drafted", "hand", "none")},
    }
    for kind in KINDS:
        totals[kind] = {word: sum(1 for row in rows if row.result(kind) == word) for word in RESULTS[kind]}
    totals["stale"] = sum(len(row.stale) for row in rows)
    return totals


def missing_kinds(row: RuleEvidence) -> list[str]:
    """The kinds of evidence a drafted act lacks (mutation only when it names one)."""
    if row.act != "drafted":
        return []
    wanted = ["legacy", "coverage"] + (["mutation"] if row.has_mutation else [])
    return [kind for kind in wanted if kind not in row.results]


def evidence_findings(rows: list[RuleEvidence], *, missing: bool = True) -> list[Finding]:
    """The guard warnings (D13): one per flagged current result and per stale key, and —
    with ``missing`` — one W_EVIDENCE_MISSING naming the rules that lack a kind."""
    findings: list[Finding] = []
    for row in rows:
        for kind in KINDS:
            record = row.results.get(kind)
            code = FLAGGED[kind].get(record.result) if record else None
            if record and code:
                detail = f": {record.reason}" if record.reason else ""
                findings.append(warning(code, f"{kind} evidence is {record.result}{detail}", element=row.key))
        if row.stale:
            findings.append(
                warning(
                    "W_EVIDENCE_STALE",
                    f"recorded {', '.join(row.stale)} evidence witnessed a scenario or an act that has "
                    "since changed; it no longer counts — run the harness again",
                    element=row.key,
                )
            )
    lacking = [row.key for row in rows if missing_kinds(row)]
    if missing and lacking:
        findings.append(
            warning(
                "W_EVIDENCE_MISSING",
                f"{len(lacking)} rule(s) with a drafted act lack current legacy, coverage or mutation "
                "evidence",
                element=", ".join(lacking[:8]),
            )
        )
    return findings


def _row_payload(row: RuleEvidence) -> dict[str, Any]:
    payload: dict[str, Any] = {"key": row.key, "act": row.act}
    for kind in KINDS:
        payload[kind] = row.result(kind)
    payload["reasons"] = {kind: record.reason for kind, record in row.results.items() if record.reason}
    coverage = row.results.get("coverage")
    if coverage is not None:
        payload["cited"] = {"hit": coverage.hit, "lines": coverage.lines}
    payload["stale"] = list(row.stale)
    payload["missing"] = missing_kinds(row)
    return payload


def acts_status(ctx: EvidenceContext) -> tuple[dict[str, Any] | None, list[Finding]]:
    """Per rule: its act and current evidence, with totals and the guard warnings."""
    try:
        rows = rule_evidence(ctx)
    except UnreadableStoreError as exc:
        return None, [exc.finding]
    payload = {
        "rules": [_row_payload(row) for row in rows],
        "totals": evidence_totals(rows),
        "store": str(evidence_path(ctx.output_dir)),
    }
    return payload, evidence_findings(rows)


def has_stores(run_dir: Path) -> bool:
    """Whether the run has an acts store or an evidence store. Without either, no
    evidence command or view reads anything more of the run (D15)."""
    return acts_path(run_dir).exists() or evidence_path(run_dir).exists()


def acts_summary(path: Path) -> tuple[dict[str, Any] | None, list[Finding]]:
    """What the report and `ds2 status` show (D20): acts and current evidence by word,
    and the flagged rules. None when the run has no acts store; an unreadable store
    comes back as its finding, never as zero counts."""
    if not (path / STATE_DIRNAME / STATE_FILENAME).is_file():
        return None, []
    if not (path / ANALYSIS_SUBDIR / RULES_RESULT_FILENAME).is_file():
        return None, []  # a run that has not extracted yet has no acts
    if not has_stores(path):
        return None, []  # no acts, no evidence: nothing is read, reconciled or reported (D15)
    ctx, findings = load_context(path)
    if ctx is None:
        return None, [f for f in findings if f.code != "E_EXTRACT_PARTIAL"]
    if not ctx.has_acts_store:
        return None, []
    try:
        rows = rule_evidence(ctx)
    except UnreadableStoreError as exc:
        return None, [exc.finding]
    summary = evidence_totals(rows)
    summary["flagged"] = [
        {"key": row.key, "kind": kind, "result": record.result, "reason": record.reason}
        for row in rows
        for kind in KINDS
        if (record := row.results.get(kind)) is not None and record.result in FLAGGED[kind]
    ]
    return summary, []


__all__ = [
    "EvidenceContext",
    "RuleEvidence",
    "acts_status",
    "acts_summary",
    "evidence_findings",
    "evidence_totals",
    "has_stores",
    "load_context",
    "missing_kinds",
    "record_evidence",
    "rule_evidence",
]
