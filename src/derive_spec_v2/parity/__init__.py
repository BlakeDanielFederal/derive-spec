"""The parity stage — deterministic skeletons, recorded verdicts, generated order.

Zero runner calls: prepare generates everything from recorded state (catalog,
gate-passed changes, data objects, dispositions), a project executes through
the adapter seams, record validates and stores what the harness emits, status
reports coverage and the first implementable change.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from derive_spec_v2.extract.pipeline import ANALYSIS_SUBDIR, RULES_RESULT_FILENAME
from derive_spec_v2.findings import Finding, error, warning
from derive_spec_v2.group import GROUPINGS_FILENAME, partial_finding
from derive_spec_v2.models.disposition import UnreadableStoreError, latest_answers, load_store
from derive_spec_v2.models.grouping import GroupingsFile
from derive_spec_v2.models.handoff import exported_change_ids, is_handed_off
from derive_spec_v2.models.parity import (
    VERDICTS,
    ParityVerdict,
    append_verdicts,
    latest_verdicts,
    load_parity,
)
from derive_spec_v2.models.rules import RuleCatalog
from derive_spec_v2.models.state import RunStateDoc
from derive_spec_v2.parity.templates import (
    DEFAULT_INTERFACE,
    HARNESS_FILENAME,
    INTERFACES,
    SHIPPED_DIGESTS,
    URL_VARIABLES,
    digest,
    harness_files,
)
from derive_spec_v2.reconcile import (
    ACCEPTANCE_REL,
    Reconciliation,
    catalog_scenario,
    reconcile,
    resolve_pair,
    verdict_is_current,
)
from derive_spec_v2.state import STATE_DIRNAME, STATE_FILENAME
from derive_spec_v2.textio import one_line, write_text_atomic
from derive_spec_v2.yamltext import insert_scalar_keys

DEPENDS_FILENAME = "depends.json"
INDEX_FILENAME = "INDEX.md"
PARITY_DIRNAME = "parity"


# ---------------------------------------------------------------------------
# run context


@dataclass
class RunContext:
    output_dir: Path
    state: RunStateDoc
    catalog: RuleCatalog
    groupings: GroupingsFile
    target: Path | None = None  # set when a command was pointed at the handed-off target


def load_run(output_dir: Path) -> tuple[RunContext | None, list[Finding]]:
    try:
        state = RunStateDoc.model_validate_json(
            (output_dir / STATE_DIRNAME / STATE_FILENAME).read_text(encoding="utf-8")
        )
        catalog = RuleCatalog.model_validate_json(
            (output_dir / ANALYSIS_SUBDIR / RULES_RESULT_FILENAME).read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as exc:
        return None, [error("E_CONFIG", f"parity needs a completed run: {exc}", where=str(output_dir))]
    # a mid-run checkpoint has no groupings yet: name the real reason first
    if (partial := partial_finding(catalog, output_dir)) is not None:
        return None, [partial]
    try:
        groupings = GroupingsFile.model_validate_json(
            (output_dir / ANALYSIS_SUBDIR / GROUPINGS_FILENAME).read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as exc:
        return None, [error("E_CONFIG", f"parity needs a completed run: {exc}", where=str(output_dir))]
    return RunContext(output_dir=output_dir, state=state, catalog=catalog, groupings=groupings), []


def gate_passed_changes(ctx: RunContext) -> list[Any]:
    return [change for change in ctx.state.propose.changes if change.status == "gate-passed"]


# ---------------------------------------------------------------------------
# prepare: per-change skeletons


def _scenarios_payload(ctx: RunContext, change: Any) -> dict[str, Any]:
    by_id = {rule.ruleId: rule for rule in ctx.catalog.confirmed}
    scenarios = [catalog_scenario(by_id[rule_id]) for rule_id in change.ruleIds if rule_id in by_id]
    return {"change": change.changeId, "system": ctx.state.system, "scenarios": scenarios}


# ---------------------------------------------------------------------------
# the parity set: the catalog's scenarios, or — once handed off — the target's


@dataclass
class ParitySet:
    """change id → key → scenario (with its hash) that parity checks.

    A run never handed off checks its catalog's rules per gate-passed change. A
    handed-off run checks the reconciled keys of the target's port changes, with
    scenarios read from their acceptance entries: corrections reach parity,
    refuted keys leave it, added keys join it.
    """

    scenarios: dict[str, dict[str, dict[str, Any]]]
    reconciliation: Reconciliation | None = None

    @property
    def handed_off(self) -> bool:
        return self.reconciliation is not None

    def is_current(self, change_id: str, key: str, verdict: ParityVerdict) -> bool:
        classification = self.reconciliation.classification(change_id, key) if self.reconciliation else None
        return verdict_is_current(
            verdict.scenarioHash,
            self.scenarios[change_id][key]["hash"],
            handed_off=self.handed_off,
            classification=classification,
        )


def parity_set(ctx: RunContext) -> tuple[ParitySet | None, list[Finding]]:
    if not is_handed_off(ctx.output_dir):
        return ParitySet(
            scenarios={
                change.changeId: {s["key"]: s for s in _scenarios_payload(ctx, change)["scenarios"]}
                for change in gate_passed_changes(ctx)
            }
        ), []
    pair, findings = resolve_pair(ctx.target or ctx.output_dir)
    if pair is None:
        return None, findings
    try:
        result = reconcile(pair)
    except UnreadableStoreError as exc:
        return None, [exc.finding]
    return ParitySet(
        scenarios={
            change.change_id: {key: k.scenario for key, k in change.parity_keys().items() if k.scenario}
            for change in result.changes
        },
        reconciliation=result,
    ), []


def _seed_payload(ctx: RunContext, change: Any) -> str:
    by_id = {rule.ruleId: rule for rule in ctx.catalog.confirmed}
    # compared as the data-objects prompt showed them (one line, fence-safe), so a consumer
    # echoed in that form still matches its rule
    names = {one_line(by_id[rid].name) for rid in change.ruleIds if rid in by_id}
    objects = [
        obj
        for obj in ctx.catalog.dataObjects
        if any(one_line(consumer) in names for consumer in obj.consumedBy)
    ]
    lines = [
        f"-- seed for {change.changeId} — generated by ds2 parity prepare (DO NOT EDIT except values)",
        "-- reserved id range for parity rows: 990000..999999 (allocate per object as needed)",
        "",
    ]
    if not objects:
        lines += ["-- (no data objects consumed by this change's rules)", ""]
    for obj in objects:
        fields = "; ".join(f"{f.name} {f.type}" for f in obj.fields) or "(no fields recorded)"
        lines += [
            f"-- object: {obj.name} ({obj.source})",
            f"--   fields: {fields}",
            f"INSERT INTO {obj.name.upper()} ( /* columns from the fields above */ ) VALUES",
            "  ( /* DS2-PARITY: fill the seeded row */ );",
            "",
        ]
    return "\n".join(lines)


def _acceptance_payload(ctx: RunContext, change: Any, index_number: int, deps: list[str], banner: str) -> str:
    by_id = {rule.ruleId: rule for rule in ctx.catalog.confirmed}
    lines = [
        banner,
        "",
        f"# Acceptance — {change.changeId}",
        "",
        f"INDEX position {index_number}."
        + (
            f" Confirm these dependencies are complete first: {', '.join(deps)}."
            if deps
            else " No dependencies."
        ),
        "",
        "Each rule closes on parity: `same`/`meets`, or a disposition-backed",
        "`expected_diff`. What the harness compares is the workspace's declared",
        "`parity.interface` (database state, plus responses under `http`).",
        "",
    ]
    for rule_id in change.ruleIds:
        rule = by_id.get(rule_id)
        if rule is None:
            continue
        lines += [
            f"## {rule_id} — {rule.name}",
            "",
            f"Given: {rule.given}",
            f"When: {rule.when}",
            f"Then: {rule.then}",
            "",
        ]
        # every entry carries all five labels — the legacy-port template's shape
        lines.append("Edge cases: " + ("; ".join(rule.edgeCases) if rule.edgeCases else "none"))
        lines += [f"Citation: `{rule.source}`", ""]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# prepare: order and index


def _dependency_graph(ctx: RunContext, changes: list[Any]) -> tuple[dict[str, list[str]], list[Finding]]:
    """slug → depended-on slugs. Defaults: every capability change depends on
    the bootstrap change; authored edges in analysis/depends.json extend them."""
    findings: list[Finding] = []
    slugs = {change.slug for change in changes}
    bootstrap = next((change.slug for change in changes if change.bootstrap), None)
    graph: dict[str, set[str]] = {change.slug: set() for change in changes}
    if bootstrap:
        for change in changes:
            if change.slug != bootstrap:
                graph[change.slug].add(bootstrap)
    authored_path = ctx.output_dir / ANALYSIS_SUBDIR / DEPENDS_FILENAME
    if authored_path.is_file():
        try:
            authored = json.loads(authored_path.read_text(encoding="utf-8"))
        except ValueError:
            findings.append(error("E_CONFIG", f"{DEPENDS_FILENAME} does not parse", where=str(authored_path)))
            authored = None
        if isinstance(authored, dict):
            for slug, deps in authored.items():
                if slug not in graph:
                    findings.append(warning("W_PARITY_MISSING", f"authored edge names unknown slug '{slug}'"))
                    continue
                for dep in deps if isinstance(deps, list) else []:
                    if dep not in slugs:
                        findings.append(
                            warning("W_PARITY_MISSING", f"edge '{slug}' names unknown slug '{dep}'")
                        )
                        continue
                    graph[slug].add(dep)
    return {slug: sorted(deps) for slug, deps in graph.items()}, findings


def _topological_order(graph: dict[str, list[str]]) -> tuple[list[list[str]], list[str] | None]:
    """Kahn tiers with a stable (slug) tiebreak; returns (tiers, cycle)."""
    remaining = {slug: set(deps) for slug, deps in graph.items()}
    tiers: list[list[str]] = []
    while remaining:
        ready = sorted(slug for slug, deps in remaining.items() if not deps)
        if not ready:
            return tiers, sorted(remaining)
        tiers.append(ready)
        for taken in ready:
            del remaining[taken]
        for deps in remaining.values():
            deps.difference_update(ready)
    return tiers, None


def _index_payload(ctx: RunContext, tiers: list[list[str]], banner: str) -> str:
    lines = [
        banner,
        "",
        f"# Implementation Order — {ctx.state.system}",
        "",
        "Parallel changes share a tier; the bootstrap change leads by construction.",
        "",
    ]
    number = 0
    for tier_index, tier in enumerate(tiers, start=1):
        lines.append(f"## Tier {tier_index}")
        for slug in tier:
            number += 1
            change = next(c for c in gate_passed_changes(ctx) if c.slug == slug)
            lines.append(f"{number}. `{change.changeId}`" + (" — bootstrap" if change.bootstrap else ""))
        lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# the interface and the workspace config


BASE_CONFIG_KEYS = {
    "harness": ".derive-spec/parity/harness.py",
    "run": "python .derive-spec/parity/harness.py openspec/changes/<change-id>",
    "profiles": "env-referenced connection profiles (never secrets in files)",
    "selection": "your change's own parity/ directory (scenarios.json, seed.sql)",
    "verdicts": "feed the harness output to: ds2 parity record --stdin <run-output>",
}


def config_path(workspace: Path) -> Path:
    """The workspace's openspec config (``config.yml`` only when it is the one present)."""
    yml = workspace / "openspec" / "config.yml"
    yaml_path = workspace / "openspec" / "config.yaml"
    return yml if yml.is_file() and not yaml_path.is_file() else yaml_path


def _load_config(path: Path) -> dict[str, Any] | None:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return None
    return data if isinstance(data, dict) else None


def recorded_interface(workspace: Path) -> tuple[str | None, list[Finding]]:
    """The interface the workspace config declares (``parity.interface``), or None."""
    data = _load_config(config_path(workspace)) or {}
    block = data.get("parity")
    value = block.get("interface") if isinstance(block, dict) else None
    if value is None:
        return None, []
    if value not in INTERFACES:
        return None, [
            error(
                "E_CONFIG",
                f"parity.interface is '{value}'; it must be one of {', '.join(INTERFACES)}",
                where=str(config_path(workspace)),
            )
        ]
    return str(value), []


def resolve_interface(
    workspace: Path, flag: str | None, *, inherit_from: Path | None = None
) -> tuple[str | None, list[Finding]]:
    """The interface to generate for: the flag, else the workspace's declaration, else
    (for a target) its run's, else ``state``. A flag that contradicts the workspace's
    own declaration is E_CONFIG — nothing may be written then."""
    own, findings = recorded_interface(workspace)
    if findings:
        return None, findings
    if flag is not None and flag not in INTERFACES:
        return None, [error("E_CONFIG", f"--interface must be one of {', '.join(INTERFACES)}, not '{flag}'")]
    if flag is not None and own is not None and flag != own:
        return None, [
            error(
                "E_CONFIG",
                f"--interface {flag} contradicts parity.interface: {own} in {config_path(workspace)}; "
                "edit the config to change the declaration",
                where=str(config_path(workspace)),
            )
        ]
    if flag or own:
        return flag or own, []
    if inherit_from is not None:
        inherited, inherited_findings = recorded_interface(inherit_from)
        if inherited_findings:
            return None, inherited_findings
        if inherited:
            return inherited, []
    return DEFAULT_INTERFACE, []


def _interface_keys(interface: str) -> dict[str, str]:
    keys = {"interface": interface}
    if interface == "http":
        keys.update(URL_VARIABLES)
    return keys


def write_parity_config(workspace: Path, wanted: dict[str, str]) -> Path | None:
    """Add the missing ``wanted`` parity keys to the workspace config as text, so every
    existing line (comments included) stays; fall back to a re-dump only when the
    text edit does not parse to exactly the merge. Returns the path when written."""
    path = config_path(workspace)
    if not path.is_file() or not wanted:
        return None
    text = path.read_text(encoding="utf-8")
    data = _load_config(path)
    if data is None:
        return None
    block = data.get("parity")
    if block is not None and not isinstance(block, dict):
        return None  # a scalar parity value is the operator's; never overwritten
    missing = {key: value for key, value in wanted.items() if key not in (block or {})}
    if not missing:
        return None
    expected = {**data, "parity": {**(block or {}), **missing}}
    edited = insert_scalar_keys(text, "parity", missing)
    try:
        ok = edited is not None and yaml.safe_load(edited) == expected
    except yaml.YAMLError:
        ok = False
    if not ok:
        edited = yaml.safe_dump(expected, sort_keys=False, allow_unicode=True, width=100)
    write_text_atomic(path, edited)
    return path


# ---------------------------------------------------------------------------
# the harness set: replaced while every file is a template ds2 shipped


@dataclass
class HarnessSetOutcome:
    written: list[Path] = field(default_factory=list)
    kept: list[Path] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    hashes: dict[str, str] = field(default_factory=dict)  # home-relative path -> sha256 written


def edited_harness_files(home: Path) -> list[str]:
    """The set's files (harness + shipped adapter names) whose text ds2 never shipped."""
    edited = []
    for rel, shipped in SHIPPED_DIGESTS.items():
        path = home / rel
        if path.is_file() and digest(path.read_bytes()) not in shipped:
            edited.append(rel)
    return sorted(edited)


def install_harness(
    home: Path, interface: str, *, absent_from: dict[str, bytes] | None = None
) -> HarnessSetOutcome:
    """Upgrade an untouched set to the current templates for ``interface``; keep an
    edited one whole (warning only when a newer harness is not installed); write
    absent files — from ``absent_from`` when given (handoff copies the run's), else
    from the templates."""
    outcome = HarnessSetOutcome()
    templates = {rel: text.encode("utf-8") for rel, text in harness_files(interface).items()}
    edited = edited_harness_files(home)
    harness_path = home / HARNESS_FILENAME
    harness_current = harness_path.is_file() and harness_path.read_bytes() == templates[HARNESS_FILENAME]
    for rel, template in templates.items():
        path = home / rel
        if not path.is_file():
            data = (absent_from or {}).get(rel, template)
        elif not edited and path.read_bytes() != template:
            data = template
        else:
            outcome.kept.append(path)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        outcome.written.append(path)
        outcome.hashes[rel] = digest(data)
    if edited and not harness_current:
        outcome.findings.append(
            warning(
                "W_PARITY_HARNESS_KEPT",
                f"kept the parity harness set: {', '.join(edited)} "
                f"{'was' if len(edited) == 1 else 'were'} edited, and a newer harness is not installed; "
                f"move the set aside and prepare again to install the {interface} templates",
                where=str(home),
            )
        )
    return outcome


# ---------------------------------------------------------------------------
# prepare


@dataclass
class PrepareResult:
    written: list[Path] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    interface: str | None = None


def _absorb(result: PrepareResult, harness: HarnessSetOutcome) -> None:
    result.written.extend(harness.written)
    result.kept.extend(str(path) for path in harness.kept)
    result.findings.extend(harness.findings)


def prepare(ctx: RunContext, interface: str | None = None) -> PrepareResult:
    result = PrepareResult()
    chosen, findings = resolve_interface(ctx.output_dir, interface)
    if chosen is None:
        result.findings.extend(findings)
        return result  # a contradicting flag writes nothing
    result.interface = chosen
    changes = gate_passed_changes(ctx)
    graph, graph_findings = _dependency_graph(ctx, changes)
    result.findings.extend(graph_findings)
    tiers, cycle = _topological_order(graph)
    if cycle:
        result.findings.append(
            error("E_PLAN_CYCLE", f"dependency cycle among: {', '.join(cycle)} — no INDEX written")
        )
        return result

    now = datetime.now(UTC).isoformat(timespec="seconds")
    run_id = ctx.state.runId
    banner = f"<!-- generated by ds2 parity prepare — DO NOT EDIT\n     at: {now}\n     run: {run_id} -->"

    # the workspace-central harness set: upgraded while untouched, else kept whole
    _absorb(result, install_harness(ctx.output_dir / STATE_DIRNAME / PARITY_DIRNAME, chosen))

    # per-change skeletons, numbered by the generated order
    number_by_slug = {
        slug: (sum(len(tier) for tier in tiers[:index]) + pos + 1)
        for index, tier in enumerate(tiers)
        for pos, slug in enumerate(tier)
    }
    deps_by_slug = {slug: deps for slug, deps in graph.items()}
    try:
        handed_off = exported_change_ids(ctx.output_dir)
    except ValueError as exc:
        result.findings.append(
            error("E_CONFIG", f"unreadable handoff record — exported changes stay frozen: {exc}")
        )
        return result
    for change in changes:
        change_dir = ctx.output_dir / "openspec" / "changes" / change.changeId
        if change.changeId in handed_off:
            result.kept.append(str(change_dir))  # frozen: the handoff baseline
            continue
        scenarios = _scenarios_payload(ctx, change)
        result.written.append(
            _write(change_dir / PARITY_DIRNAME / "scenarios.json", json.dumps(scenarios, indent=1))
        )
        result.written.append(_write(change_dir / PARITY_DIRNAME / "seed.sql", _seed_payload(ctx, change)))
        result.written.append(
            _write(
                change_dir / "tests" / "acceptance.md",
                _acceptance_payload(
                    ctx, change, number_by_slug[change.slug], deps_by_slug[change.slug], banner
                ),
            )
        )

    index_path = ctx.output_dir / "openspec" / INDEX_FILENAME
    write_text_atomic(index_path, _index_payload(ctx, tiers, banner))
    result.written.append(index_path)
    declared = interface or recorded_interface(ctx.output_dir)[0]
    wanted = {**BASE_CONFIG_KEYS, **(_interface_keys(declared) if declared else {})}
    if (config := write_parity_config(ctx.output_dir, wanted)) is not None:
        result.written.append(config)
    return result


def prepare_target(ctx: RunContext, interface: str | None = None) -> PrepareResult:
    """Target mode: rewrite only each ACTIVE port change's parity/scenarios.json
    from its acceptance entries (the reconciled keys), so a correction reaches
    the harness; upgrade the target's untouched harness set. Acceptance files,
    seeds, specs, and archived changes stay as they are, and the target's config
    is written only to record an ``--interface`` declaration."""
    result = PrepareResult()
    assert ctx.target is not None
    chosen, findings = resolve_interface(ctx.target, interface, inherit_from=ctx.output_dir)
    if chosen is None:
        result.findings.extend(findings)
        return result
    result.interface = chosen
    pset, findings = parity_set(ctx)
    if pset is None or pset.reconciliation is None:
        result.findings.extend(
            findings or [error("E_CONFIG", "prepare <target> needs a handed-off run", where=str(ctx.target))]
        )
        return result
    for change in pset.reconciliation.changes:
        if change.location != "active":
            result.kept.append(str(change.directory))
            continue
        payload = {
            "change": change.change_id,
            "system": ctx.state.system,
            "generatedFrom": ACCEPTANCE_REL,
            "scenarios": list(pset.scenarios[change.change_id].values()),
        }
        result.written.append(
            _write(change.directory / PARITY_DIRNAME / "scenarios.json", json.dumps(payload, indent=1))
        )
    _absorb(result, install_harness(ctx.target / STATE_DIRNAME / PARITY_DIRNAME, chosen))
    if interface is not None and (config := write_parity_config(ctx.target, _interface_keys(interface))):
        result.written.append(config)
    return result


def _write(path: Path, text: str) -> Path:
    write_text_atomic(path, text)
    return path


# ---------------------------------------------------------------------------
# record


def record_verdicts(ctx: RunContext, text: str) -> tuple[int, list[Finding]]:
    """Validate and append harness verdicts. Returns (recorded, findings)."""
    findings: list[Finding] = []
    try:
        payload = json.loads(text)
    except ValueError as exc:
        return 0, [error("E_PARITY_VOCAB", f"verdict input is not JSON: {exc}")]
    entries = payload.get("verdicts") if isinstance(payload, dict) else None
    if not isinstance(entries, list):
        return 0, [error("E_PARITY_VOCAB", 'verdict input must be {"verdicts": [...]}')]

    pset, set_findings = parity_set(ctx)
    if pset is None:
        return 0, set_findings
    scenarios_by_change = pset.scenarios
    try:
        dispositions = latest_answers(load_store(ctx.output_dir))
    except UnreadableStoreError as exc:  # expected_diff needs the recorded answers
        return 0, [exc.finding]
    records: list[ParityVerdict] = []
    for entry in entries:
        if not isinstance(entry, dict):
            findings.append(error("E_PARITY_VOCAB", "each verdict must be an object"))
            continue
        rule_id = str(entry.get("ruleId", ""))
        change_id = str(entry.get("change", ""))
        verdict = str(entry.get("verdict", ""))
        if change_id not in scenarios_by_change:
            findings.append(error("E_PARITY_UNKNOWN", f"unknown change '{change_id}'", element=rule_id))
            continue
        if rule_id not in scenarios_by_change[change_id]:
            findings.append(
                error(
                    "E_PARITY_UNKNOWN", f"rule {rule_id} is not in {change_id}'s scenarios", element=rule_id
                )
            )
            continue
        if verdict not in VERDICTS:
            findings.append(
                error("E_PARITY_VOCAB", f"'{verdict}' is outside the vocabulary", element=rule_id)
            )
            continue
        expected_note = ""
        if verdict == "expected_diff":
            answer = dispositions.get(rule_id)
            if answer is None or answer.disposition != "change":
                findings.append(
                    error(
                        "E_PARITY_UNBACKED",
                        f"expected_diff for {rule_id} has no recorded change disposition",
                        element=rule_id,
                    )
                )
                continue
            expected_note = answer.note
        current = scenarios_by_change[change_id][rule_id]["hash"]
        echoed = str(entry.get("scenarioHash") or "")
        if echoed and echoed != current:
            findings.append(
                warning(
                    "W_PARITY_STALE",
                    f"{change_id}: the verdict for {rule_id} witnessed a scenario that has since "
                    "changed; it is recorded but does not count — re-run the harness",
                    element=rule_id,
                )
            )
        records.append(
            ParityVerdict(
                ruleId=rule_id,
                change=change_id,
                verdict=verdict,
                expectedNote=expected_note,
                runId=str(entry.get("runId", "")),
                date=str(entry.get("date", "")),
                scenarioHash=echoed or current,
            )
        )
    if records:
        append_verdicts(ctx.output_dir, records)
    return len(records), findings


# ---------------------------------------------------------------------------
# status


def parity_status(ctx: RunContext) -> tuple[dict[str, Any] | None, list[Finding]]:
    """Per gate-passed change: covered/missing verdicts; the first implementable."""
    changes = gate_passed_changes(ctx)
    pset, set_findings = parity_set(ctx)
    if pset is None:
        return None, set_findings
    if not changes and not pset.scenarios:
        return {"changes": [], "next": None, "missing": 0}, []
    verdicts = latest_verdicts(load_parity(ctx.output_dir))
    graph, _findings = _dependency_graph(ctx, changes)
    tiers, cycle = _topological_order(graph)
    if cycle is not None:
        return None, [error("E_PLAN_CYCLE", f"dependency cycle among: {', '.join(cycle)}")]
    passed = {change.slug for change in changes}
    bootstrap = {change.changeId for change in changes if change.bootstrap}
    per_change: list[dict[str, Any]] = []
    missing_findings: list[Finding] = []
    total_missing = 0
    for change_id, scenarios in pset.scenarios.items():
        covered: set[str] = set()
        stale: list[str] = []
        for key in scenarios:
            record = verdicts.get((change_id, key))
            if record is None:
                continue
            if pset.is_current(change_id, key, record):
                covered.add(key)
            else:
                stale.append(key)
        missing = sorted(set(scenarios) - covered)
        total_missing += len(missing)
        if stale:
            missing_findings.append(
                warning(
                    "W_PARITY_STALE",
                    f"{change_id}: {len(stale)} verdict(s) witnessed a scenario that has since changed",
                    element=", ".join(sorted(stale)[:8]),
                )
            )
        if missing:
            missing_findings.append(
                warning(
                    "W_PARITY_MISSING",
                    f"{change_id}: {len(missing)} rule(s) without a current parity verdict",
                    element=", ".join(missing[:8]),
                )
            )
        per_change.append(
            {
                "change": change_id,
                "bootstrap": change_id in bootstrap,
                "rules": len(scenarios),
                "covered": len(covered),
                "missing": missing,
                "stale": sorted(stale),
            }
        )
    # first implementable: first in index order whose deps are all gate-passed
    order = [slug for tier in tiers for slug in tier]
    by_slug = {change.slug: change for change in changes}
    next_change = None
    for slug in order:
        if all(dep in passed for dep in graph.get(slug, [])):
            next_change = by_slug[slug].changeId
            break
    return {
        "changes": per_change,
        "next": next_change,
        "missing": total_missing,
    }, missing_findings


__all__ = [
    "DEPENDS_FILENAME",
    "INDEX_FILENAME",
    "ParitySet",
    "PrepareResult",
    "gate_passed_changes",
    "load_run",
    "parity_set",
    "parity_status",
    "prepare",
    "prepare_target",
    "record_verdicts",
]
