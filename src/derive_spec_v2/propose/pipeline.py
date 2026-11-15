"""Stage C — per-grouping OpenSpec proposal packages.

The openspec CLI is the deterministic driver (init → new change → status →
instructions → validate --strict); the runner only drafts artifact CONTENT
(``{"content": ...}``), which this pipeline writes to the resolved output path.
The bootstrap group is proposed FIRST and becomes concrete when the operator
provided a target stack/architecture. Gate failures get up to three repair
drafts with the issues fed back; a change that still fails is recorded
gate-failed and the run continues.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import Config
from derive_spec_v2.findings import Finding, error, warning
from derive_spec_v2.group import GROUPINGS_FILENAME, load_catalog, partial_finding
from derive_spec_v2.models.disposition import (
    DispositionEntry,
    UnreadableStoreError,
    latest_answers,
    load_store,
)
from derive_spec_v2.models.grouping import Grouping, GroupingsFile
from derive_spec_v2.models.rules import RuleCard
from derive_spec_v2.models.state import ChangeStatus, RunStateDoc, StageStatus, TargetInput
from derive_spec_v2.packet import carried_ids, contradicted_keys, needs_call
from derive_spec_v2.prompts import render, untrusted_block
from derive_spec_v2.propose import openspec_cli as osc
from derive_spec_v2.propose.mapping import (
    ArtifactContent,
    change_notes_block,
    gate_feedback_block,
    group_block,
    issue_to_artifact,
    open_questions_block,
    out_of_scope_block,
    requirement_key_issues,
    rule_card_block,
    trace_record,
    workspace_block,
)
from derive_spec_v2.runner import Runner, RunnerCall, run_keyed
from derive_spec_v2.spec_grammar import stamp as stamp_legacy
from derive_spec_v2.spec_grammar import strip as strip_legacy
from derive_spec_v2.state import Journal
from derive_spec_v2.textio import fence, write_text_atomic

ANALYSIS_SUBDIR = "analysis"
RULES_RESULT_FILENAME = "rules_result.json"
TRACE_SUBDIR = "trace"
GATE_REPAIR_ATTEMPTS = 3

ARTIFACT_TEMPLATES = {
    "proposal": "artifact_proposal.md",
    "specs": "artifact_specs.md",
    "design": "artifact_design.md",
    "tasks": "artifact_tasks.md",
}
# which artifacts each artifact's prompt may read as dependencies
DEPENDENCIES = {"proposal": [], "specs": ["proposal"], "design": ["proposal"], "tasks": ["specs", "design"]}


@dataclass
class ProposeOutcome:
    changes: list[ChangeStatus] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    outOfScope: list[str] = field(default_factory=list)  # slugs of groups whose every rule is skipped


def load_groupings(output_dir: Path) -> GroupingsFile:
    path = output_dir / ANALYSIS_SUBDIR / GROUPINGS_FILENAME
    return GroupingsFile.model_validate(json.loads(path.read_text(encoding="utf-8")))


def group_failed_finding(state: RunStateDoc, output_dir: Path) -> Finding | None:
    """`E_CONFIG` (exit 2) when the group stage is recorded failed — e.g. its
    GROUPINGS.json failed the partition check (E_GROUP_PARTITION): nothing is
    drafted from a grouping the stage did not complete."""
    if state.group.status is not StageStatus.FAILED:
        return None
    return error(
        "E_CONFIG",
        "the group stage is recorded failed, so nothing is drafted; an E_GROUP_PARTITION "
        "failure lists its violations in GROUPINGS.json's verification block — `ds2 group "
        f"{output_dir} --resume` once the grouping can pass",
        where=str(output_dir / ANALYSIS_SUBDIR / GROUPINGS_FILENAME),
    )


def change_id_for(group: Grouping) -> str:
    return f"derive-{group.slug}"


def reset_change(output_dir: Path, state: RunStateDoc, slug: str) -> str:
    """Forget one drafted change so the next ``run_propose(only=slug)`` drafts it
    again from the current dispositions: its directory and its state entry go;
    the journal stays, so every call whose prompt is unchanged replays free.

    The stage reopens until the change is recorded again, so a redraft stopped
    partway (an outage) leaves a run `ds2 resume` finishes (D21)."""
    change_id = f"derive-{slug}"
    shutil.rmtree(output_dir / "openspec" / "changes" / change_id, ignore_errors=True)
    state.propose.changes = [c for c in state.propose.changes if c.changeId != change_id]
    state.propose.status = StageStatus.PENDING
    return change_id


def _target_block(group: Grouping, target: TargetInput | None, artifact: str) -> str:
    if not group.bootstrap:
        return ""
    if target is None or not (target.stack or target.architectureMd):
        return (
            "No target stack or architecture was provided. Keep everything "
            "target-agnostic: describe the foundation in terms of what it must "
            "provide, and add an Open Question in design.md for choosing the "
            "target stack."
        )
    parts = ["TARGET STACK (provided by the operator, binding): " + (target.stack or "unspecified")]
    if target.architectureMd:
        parts.append(
            "TARGET ARCHITECTURE (provided, binding):\n" + fence("ARCHITECTURE", target.architectureMd)
        )
    if artifact == "tasks" and target.stack:
        parts.append(
            "The tasks include concrete scaffold steps: project init for this "
            "stack, build tooling, the domain model from the data objects, "
            "persistence setup, CI, and a smoke test."
        )
    return "\n\n".join(parts)


def _dependencies_block(change_dir: Path, artifact: str) -> str:
    """Written dependency artifacts, fenced, re-read from disk."""
    blocks = []
    for dep in DEPENDENCIES[artifact]:
        content = _read_dependency(change_dir, dep)
        if content:
            blocks.append(fence(dep.upper(), content))
    if not blocks:
        return ""
    return "Already-written artifacts this draft must stay consistent with:\n\n" + "\n\n".join(blocks)


def _read_dependency(change_dir: Path, artifact: str) -> str:
    if artifact == "specs":
        # the single capability spec this pipeline writes, without ds2's legacy lines:
        # the prompt (and its call key) is the same as for the spec as drafted (D2)
        for spec in sorted((change_dir / "specs").rglob("spec.md")):
            return strip_legacy(spec.read_text(encoding="utf-8"))
        return ""
    path = change_dir / f"{artifact}.md"
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def artifact_call(
    artifact: str,
    change_id: str,
    group: Grouping,
    rules: list[RuleCard],
    *,
    instruction: dict[str, Any],
    output_path: Path,
    change_dir: Path,
    source: Path,
    cfg: Config,
    target: TargetInput | None,
    dispositions: str = "",
    feedback: str = "",
    attempt: int = 1,
) -> RunnerCall:
    """One drafting call. ``feedback`` (the gate's issues) makes it a gate repair;
    ``attempt`` n ≥ 2 enters the inputs so each repair asks again (D9)."""
    template = ARTIFACT_TEMPLATES[artifact]
    relative_output = _change_relative(output_path, change_dir)
    prompt = render(
        template,
        untrusted=untrusted_block(),
        change_name=change_id,
        group=group_block(group.name, group.rationale),
        capability=group.capability,
        target_block=_target_block(group, target, artifact),
        dispositions=dispositions,
        openspec_instruction=instruction.get("instruction", ""),
        workspace=workspace_block(instruction),
        openspec_template=instruction.get("template", ""),
        output_path=relative_output,
        rules="\n\n".join(rule_card_block(rule) for rule in rules),
        dependencies=_dependencies_block(change_dir, artifact),
        bootstrap_design_hint=(
            " For the setup/scaffolding change, record the target stack decision "
            "(or that the stack choice is open)."
            if group.bootstrap
            else ""
        ),
        target_tasks=_target_block(group, target, "tasks") if artifact == "tasks" else "",
        feedback=gate_feedback_block(feedback),
    )
    inputs: dict[str, Any] = {
        "artifact": artifact,
        "change": change_id,
        "rules": [r.ruleId for r in rules],
        "output": relative_output,  # change-relative: a copied or moved run replays (D10)
    }
    if feedback:
        inputs["feedback"] = feedback
    if attempt >= 2:
        inputs["attempt"] = attempt
    return RunnerCall(
        template=artifact,
        prompt=prompt,
        inputs=inputs,
        cwd=source,
        schema_model=ArtifactContent,
        read_only=True,
        label=f"{change_id}:{artifact}",
        phase="propose",
        timeout_s=cfg.runner.timeout_s,
    )


def _change_relative(output_path: Path, change_dir: Path) -> str:
    """``output_path`` relative to the change directory (symlinks resolved, so a
    real path openspec reports still matches); absolute only outside it."""
    try:
        return output_path.resolve().relative_to(change_dir.resolve()).as_posix()
    except ValueError:
        return str(output_path)


def _resolve_output_path(artifact: dict[str, Any], group: Grouping, change_dir: Path) -> Path:
    if artifact["id"] == "specs":
        return change_dir / "specs" / group.capability / "spec.md"
    return Path(artifact.get("resolvedOutputPath") or change_dir / str(artifact.get("outputPath", "")))


def _has_content(change_dir: Path, artifact: dict[str, Any]) -> bool:
    """The artifact exists with non-blank content (openspec reports a blank file done)."""
    pattern = str(artifact.get("outputPath") or f"{artifact['id']}.md")
    files = sorted(change_dir.glob(pattern)) if any(c in pattern for c in "*?[") else [change_dir / pattern]
    return any(path.is_file() and path.read_text(encoding="utf-8").strip() for path in files)


def propose_refusal(state: RunStateDoc, output_dir: Path, only: str | None = None) -> Finding | None:
    """Why nothing may be drafted, decided before anything is written (and before
    ``--redraft`` removes a change): the group stage failed, the catalog is a
    mid-run checkpoint (E_EXTRACT_PARTIAL), the dispositions store exists but
    cannot be read (E_CONFIG — drafting as if nothing were answered would drop
    every recorded answer, D15), or ``--only`` names no group (E_CONFIG).
    Missing files are left for ``run_propose`` to report."""
    if (refusal := group_failed_finding(state, output_dir)) is not None:
        return refusal
    try:
        catalog = load_catalog(output_dir)
    except (OSError, ValueError):
        catalog = None
    if catalog is not None and (partial := partial_finding(catalog, output_dir)) is not None:
        return partial
    try:
        load_store(output_dir)
    except UnreadableStoreError as exc:
        return exc.finding
    if only:
        try:
            slugs = [group.slug for group in load_groupings(output_dir).groups]
        except (OSError, ValueError):
            return None
        if only not in slugs:
            return error(
                "E_CONFIG",
                f"--only {only}: GROUPINGS.json holds no group '{only}' (groups: {', '.join(slugs)})",
                where=str(output_dir / ANALYSIS_SUBDIR / GROUPINGS_FILENAME),
            )
    return None


def run_propose(
    *,
    source: Path,
    output_dir: Path,
    cfg: Config,
    runner: Runner,
    journal: Journal,
    budgets: Budgets,
    state: RunStateDoc,
    only: str | None = None,
) -> ProposeOutcome:
    """Stage C. Writes openspec/changes/derive-<slug>/… per group, bootstrap first.

    ``only`` drafts one group: its result merges into the recorded changes, and
    the stage turns done only once every group has a recorded change or is out
    of scope (every rule skipped) — so ``ds2 resume`` drafts the rest (D21)."""
    out = ProposeOutcome()
    analysis = output_dir / ANALYSIS_SUBDIR
    if (refusal := propose_refusal(state, output_dir, only)) is not None:
        out.findings.append(refusal)
        return out
    try:
        osc.init_workspace(output_dir, cfg.openspec.context)
    except osc.OpenSpecError as exc:
        out.findings.append(error("E_OPENSPEC_MISSING", str(exc)))
        return out
    try:
        groupings = load_groupings(output_dir)
        catalog = load_catalog(output_dir)
        rules_by_id = {r.ruleId: r for r in catalog.confirmed}
    except (OSError, ValueError) as exc:
        out.findings.append(error("E_CONFIG", f"stage prerequisites missing: {exc}", where=str(analysis)))
        return out

    answers = latest_answers(load_store(output_dir))  # optional steering; empty by default
    carried = carried_ids(output_dir)  # rules carrying a prior run's answers need a call too
    # a current legacy contradiction needs a call too (W_PACKET_OPEN warns, never gates: an
    # evidence store that cannot be read only leaves those rules out of the warning)
    contradicted, _evidence_findings = contradicted_keys(output_dir)
    recorded = {change.changeId for change in state.propose.changes}

    for group in groupings.groups:  # bootstrap group is stored first
        if only and group.slug != only:
            continue
        group_rules = [rules_by_id[rid] for rid in group.ruleIds if rid in rules_by_id]
        if change_id_for(group) not in recorded and _all_skipped(group_rules, answers):
            # nothing to require: no change, listed as out of scope (a recorded change
            # stands until `propose --only <slug> --redraft`, like any late answer)
            out.outOfScope.append(group.slug)
            continue
        # the deterministic packet labels decide which rules need a person;
        # W_PACKET_OPEN records what nobody decided — a warning, never a gate
        undecided = [
            r
            for r in group_rules
            if needs_call(r, catalog.coverage, carried, contradicted) and (r.ruleId or "") not in answers
        ]
        if undecided:
            out.findings.append(
                warning(
                    "W_PACKET_OPEN",
                    f"{change_id_for(group)}: {len(undecided)} flagged rule(s) have no recorded "
                    "disposition (keep-by-default); build and answer a packet to steer them",
                    element=", ".join(r.ruleId or "" for r in undecided[:8]),
                )
            )
        try:
            change, notes = _propose_one(
                group=group,
                rules_by_id=rules_by_id,
                source=source,
                output_dir=output_dir,
                cfg=cfg,
                runner=runner,
                journal=journal,
                budgets=budgets,
                state=state,
                answers=answers,
            )
            out.findings.extend(notes)
        except osc.OpenSpecError as exc:
            change = ChangeStatus(
                changeId=change_id_for(group),
                slug=group.slug,
                capability=group.capability,
                bootstrap=group.bootstrap,
                ruleIds=list(group.ruleIds),
                status="gate-failed",
                issues=[f"ERROR E_OPENSPEC_MISSING: {exc}"],
            )
            _record_change(state, change)
        if change.status == "gate-failed":
            # the gate's own finding: printed, recorded with the invocation, and in the report
            out.findings.append(
                error(
                    "E_GATE_FAILED",
                    f"{change.changeId}: the gate still fails after {change.gateAttempts} repair(s) "
                    f"({len(change.issues)} issue(s), listed in the change's gate issues)",
                    element=change.changeId,
                )
            )
        out.changes.append(change)

    if only:
        kept = [slug for slug in state.propose.outOfScope if slug != only]
        state.propose.outOfScope = [*kept, *out.outOfScope]
    else:
        state.propose.changes = out.changes
        state.propose.outOfScope = list(out.outOfScope)
    recorded = {change.changeId for change in state.propose.changes}
    if all(
        change_id_for(group) in recorded or group.slug in state.propose.outOfScope
        for group in groupings.groups
    ):
        state.propose.status = StageStatus.DONE
        journal.append_stage(
            "propose",
            "done",
            changes=len(state.propose.changes),
            passed=sum(1 for c in state.propose.changes if c.status == "gate-passed"),
        )
    return out


def _all_skipped(rules: list[RuleCard], answers: dict[str, DispositionEntry]) -> bool:
    """Every rule of a group has a latest `skip` disposition."""
    return bool(rules) and all(
        (entry := answers.get(rule.ruleId or "")) is not None and entry.disposition == "skip"
        for rule in rules
    )


def _propose_one(
    *,
    group: Grouping,
    rules_by_id: dict[str, RuleCard],
    source: Path,
    output_dir: Path,
    cfg: Config,
    runner: Runner,
    journal: Journal,
    budgets: Budgets,
    state: RunStateDoc,
    answers: dict[str, DispositionEntry] | None = None,
) -> tuple[ChangeStatus, list[Finding]]:
    """Draft one change and gate it; returns its status and the drafting notes
    (W_BUDGET_TRUNCATED / E_RUNNER_FAILED, each naming the change and artifact)."""
    change_id = change_id_for(group)
    answers = answers or {}
    group_rules = [rules_by_id[rid] for rid in group.ruleIds if rid in rules_by_id]

    def disp(rule: RuleCard) -> str:
        entry = answers.get(rule.ruleId or "")
        return entry.disposition if entry else ""

    def note(rule: RuleCard) -> str:
        entry = answers.get(rule.ruleId or "")
        return entry.note if entry else ""

    # dispositions split the group: keep/default rules draft requirements;
    # skipped rules leave requirements but stay visible in the proposal
    active = [r for r in group_rules if disp(r) != "skip"]
    skipped = [(r, note(r)) for r in group_rules if disp(r) == "skip"]
    changed = [(r, note(r)) for r in group_rules if disp(r) == "change"]
    not_sure = [
        (r, note(r) or r.smeQuestion or "confirm with an SME") for r in group_rules if disp(r) == "not-sure"
    ]
    # the steering per artifact, computed once: the draft and every repair carry the same (D21)
    steering = {
        "proposal": out_of_scope_block(skipped),
        "design": "\n\n".join(
            block for block in (change_notes_block(changed), open_questions_block(not_sure)) if block
        ),
    }
    rules = active
    cards = {r.ruleId: r for r in rules if r.ruleId}  # the keys this change holds
    existing = next((c for c in state.propose.changes if c.changeId == change_id), None)
    status = existing or ChangeStatus(
        changeId=change_id,
        slug=group.slug,
        capability=group.capability,
        bootstrap=group.bootstrap,
        ruleIds=[r.ruleId for r in rules],
    )
    if status.status == "gate-passed":
        return status, []

    change_dir = output_dir / "openspec" / "changes" / change_id
    if not (change_dir / ".openspec.yaml").is_file():
        osc.new_change(output_dir, change_id)
    status.status = "partial"
    # budget and draft problems, per artifact — kept apart from the gate's issues
    # (they never route a repair) and re-appended after every validate
    notes: dict[str, Finding] = {}

    def draft(artifact_id: str, output_path: Path, feedback: str = "", attempt: int = 1) -> None:
        payload, _findings = run_keyed(
            runner,
            artifact_call(
                artifact_id,
                change_id,
                group,
                rules,
                instruction=osc.instructions(output_dir, change_id, artifact_id),
                output_path=output_path,
                change_dir=change_dir,
                source=source,
                cfg=cfg,
                target=state.target,
                dispositions=steering.get(artifact_id, ""),
                feedback=feedback,
                attempt=attempt,
            ),
            journal=journal,
            budgets=budgets,
            retries=cfg.runner.retries,
        )
        if isinstance(payload, ArtifactContent) and payload.content.strip():
            content = payload.content.strip() + "\n"
            if artifact_id == "specs":
                # D2: ds2 writes each requirement's legacy lines from the cards, never the model
                content = stamp_legacy(content, cards)
            write_text_atomic(output_path, content)
            notes.pop(artifact_id, None)
            if artifact_id not in status.artifacts:
                status.artifacts.append(artifact_id)
        elif not feedback:  # a blank file is never written; a failed repair keeps the earlier draft
            notes[artifact_id] = error("E_RUNNER_FAILED", f"{change_id}: no usable draft for {artifact_id}")

    status_payload = osc.status(output_dir, change_id)
    done_artifacts = {a["id"] for a in status_payload.get("artifacts", []) if a.get("status") == "done"}
    dag = osc.artifact_dag(status_payload)
    for artifact in dag:
        if artifact["id"] in done_artifacts and _has_content(change_dir, artifact):
            if artifact["id"] not in status.artifacts:
                status.artifacts.append(artifact["id"])
            continue
        if not budgets.can_spawn(1):
            notes[artifact["id"]] = warning(
                "W_BUDGET_TRUNCATED", f"{change_id}: {artifact['id']} skipped, budget exhausted"
            )
            continue
        draft(artifact["id"], _resolve_output_path(artifact, group, change_dir))

    def gate() -> tuple[bool, list[str]]:
        """Strict validate, plus what it does not check: every artifact present and
        non-blank, capability coverage, and requirement keys (D21, D26)."""
        ok, issues, _findings = osc.validate_result(osc.validate(output_dir, change_id))
        extra = [
            *(
                f"[MISSING] {a.get('outputPath') or a['id']}: the {a['id']} artifact is missing or blank"
                for a in dag
                if not _has_content(change_dir, a)
            ),
            *(f"{cap}: listed without a delta spec" for cap in osc.capability_coverage(change_dir)),
            *_key_issues(change_dir, list(group.ruleIds)),
        ]
        return ok and not extra, [*issues, *extra]

    ok, issues = gate()
    attempts = 0
    while not ok and attempts < GATE_REPAIR_ATTEMPTS and budgets.can_spawn(1):
        attempts += 1
        status.gateAttempts = attempts
        re_draft = {issue_to_artifact(issue) for issue in issues}
        for artifact_id in sorted(re_draft, key=lambda a: list(ARTIFACT_TEMPLATES).index(a)):
            artifact = {
                "id": artifact_id,
                "outputPath": "specs/**/*.md" if artifact_id == "specs" else f"{artifact_id}.md",
            }
            output_path = _resolve_output_path(artifact, group, change_dir)
            draft(artifact_id, output_path, feedback="\n".join(issues), attempt=attempts)
        ok, issues = gate()

    status.status = "gate-passed" if ok else "gate-failed"
    status.issues = [*(finding.render() for finding in notes.values()), *issues][:20]
    _write_trace(output_dir, change_id, group, group_rules, answers)
    _record_change(state, status)
    return status, list(notes.values())


def _key_issues(change_dir: Path, rule_ids: list[str]) -> list[str]:
    issues: list[str] = []
    for spec in sorted((change_dir / "specs").rglob("spec.md")):
        rel = spec.relative_to(change_dir).as_posix()
        issues.extend(requirement_key_issues(spec.read_text(encoding="utf-8"), rel, rule_ids))
    return issues


def _write_trace(
    output_dir: Path,
    change_id: str,
    group: Grouping,
    rules: list[RuleCard],
    answers: dict[str, DispositionEntry],
) -> None:
    trace_dir = output_dir / ANALYSIS_SUBDIR / TRACE_SUBDIR
    records = [
        trace_record(
            rule,
            group.capability,
            f"specs/{group.capability}/spec.md",
            disposition=(entry.disposition if (entry := answers.get(rule.ruleId or "")) else ""),
        )
        for rule in rules
    ]
    write_text_atomic(trace_dir / f"{change_id}.json", json.dumps(records, indent=1))


def _record_change(state: RunStateDoc, status: ChangeStatus) -> None:
    for index, existing in enumerate(state.propose.changes):
        if existing.changeId == status.changeId:
            state.propose.changes[index] = status
            return
    state.propose.changes.append(status)
