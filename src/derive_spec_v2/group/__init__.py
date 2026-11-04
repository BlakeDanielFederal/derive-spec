"""Stage B — bootstrap-first logical grouping of the rule catalog."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import Config
from derive_spec_v2.extract.pipeline import ANALYSIS_SUBDIR, RULES_RESULT_FILENAME
from derive_spec_v2.findings import Finding, error, warning
from derive_spec_v2.models.grouping import (
    BootstrapSelection,
    Grouping,
    GroupingsChunk,
    GroupingsFile,
    PartitionCheck,
)
from derive_spec_v2.models.rules import DataObject, RuleCard, RuleCatalog
from derive_spec_v2.models.state import RunStateDoc, StageStatus
from derive_spec_v2.prompts import render, untrusted_block
from derive_spec_v2.runner import Runner, RunnerCall, run_keyed
from derive_spec_v2.state import Journal
from derive_spec_v2.textio import fence, one_line, write_text_atomic
from derive_spec_v2.util import chunked

GROUPINGS_FILENAME = "GROUPINGS.json"
GROUP_CHUNK = 150
REPAIR_ATTEMPTS = 3


# ---------------------------------------------------------------------------
# calls


def _card_lines(rules: list[RuleCard]) -> str:
    lines = []
    for rule in rules:
        rid = rule.ruleId or "?"
        lines.append(
            f"- {rid} | {one_line(rule.category, 20)} | {one_line(rule.priority, 4)} | "
            f"{one_line(rule.name, 100)} | {one_line(rule.source, 120)} | {one_line(rule.confidence, 10)}"
        )
    return "\n".join(lines)


def _call(
    template: str,
    prompt: str,
    inputs: dict[str, Any],
    source: Path,
    cfg: Config,
    schema_model: type,
    label: str,
) -> RunnerCall:
    return RunnerCall(
        template=template,
        prompt=prompt,
        inputs=inputs,
        cwd=source,
        schema_model=schema_model,
        read_only=True,
        label=label,
        phase="group",
        timeout_s=cfg.runner.timeout_s,
    )


def bootstrap_call(
    rules: list[RuleCard], data_objects: list[DataObject], source: Path, cfg: Config
) -> RunnerCall:
    objects = (
        "\n".join(
            f"- {one_line(obj.name, 80)} ({one_line(obj.source, 100)}); used by: "
            + ", ".join(one_line(c, 60) for c in obj.consumedBy)
            for obj in data_objects
        )
        or "- (no data objects were cataloged)"
    )
    prompt = render(
        "bootstrap_rules.md",
        untrusted=untrusted_block(),
        rules=fence("CATALOG", _card_lines(rules)),
        data_objects=fence("DATA_OBJECTS", objects),
    )
    return _call(
        "bootstrap_rules",
        prompt,
        {"ids": [r.ruleId for r in rules]},
        source,
        cfg,
        BootstrapSelection,
        "bootstrap-selection",
    )


def group_call(
    rules: list[RuleCard], source: Path, cfg: Config, *, prior: list[str] = (), feedback: str = ""
) -> RunnerCall:
    prior_text = (
        "Groups already named by earlier calls (do not reuse these names or split them):\n"
        + "\n".join(f"- {name}" for name in prior)
        if prior
        else ""
    )
    feedback_text = (
        "Your previous grouping had these partition violations — fix every one:\n" + feedback
        if feedback
        else ""
    )
    prompt = render(
        "group_rules.md",
        untrusted=untrusted_block(),
        rules=fence("CATALOG", _card_lines(rules)),
        prior=prior_text,
        feedback=feedback_text,
    )
    inputs: dict[str, Any] = {"ids": [r.ruleId for r in rules]}
    if feedback:
        inputs["feedback"] = feedback
    return _call("group_rules", prompt, inputs, source, cfg, GroupingsChunk, "grouping")


# ---------------------------------------------------------------------------
# partition verification + mechanical fallback


def verify_partition(groups: list[Grouping], all_ids: list[str], *, expect_bootstrap: bool) -> list[str]:
    """Deterministic check: every rule id exactly once, no unknowns, ≥2 rules
    per group, unique slugs, at most one bootstrap group — and it is first."""
    violations: list[str] = []
    known = set(all_ids)
    seen: dict[str, str] = {}
    for group in groups:
        for rid in group.ruleIds:
            if rid not in known:
                violations.append(f"{group.slug}: unknown rule id {rid}")
            elif rid in seen:
                violations.append(f"{rid} is in both {seen[rid]} and {group.slug}")
            else:
                seen[rid] = group.slug
    missing = [rid for rid in all_ids if rid not in seen]
    if missing:
        violations.append(f"unassigned rules: {', '.join(missing[:20])}")
    for group in groups:
        if len(group.ruleIds) < 2:
            violations.append(f"{group.slug}: fewer than 2 rules")
    slugs = [group.slug for group in groups]
    duplicates = sorted({slug for slug in slugs if slugs.count(slug) > 1})
    if duplicates:
        violations.append(f"duplicate slugs: {', '.join(duplicates)}")
    bootstraps = [index for index, group in enumerate(groups) if group.bootstrap]
    if len(bootstraps) > 1:
        violations.append("more than one bootstrap group")
    elif expect_bootstrap and not bootstraps:
        violations.append("the bootstrap group is missing")
    elif bootstraps and bootstraps[0] != 0:
        violations.append("the bootstrap group must be first")
    return violations


# ---------------------------------------------------------------------------
# stage


class GroupOutcome:
    def __init__(self) -> None:
        self.groupings: GroupingsFile | None = None
        self.findings: list[Finding] = []


def load_catalog(output_dir: Path) -> RuleCatalog:
    path = output_dir / ANALYSIS_SUBDIR / RULES_RESULT_FILENAME
    data = json.loads(path.read_text(encoding="utf-8"))
    return RuleCatalog.model_validate(data)


def partial_finding(catalog: RuleCatalog, output_dir: Path) -> Finding | None:
    """`E_EXTRACT_PARTIAL` when the catalog is a mid-run checkpoint: ids do not
    exist yet, so nothing keyed on them (group, packet, parity) may proceed."""
    if not catalog.partial:
        return None
    phase = catalog.progress.phase if catalog.progress else "unknown"
    return error(
        "E_EXTRACT_PARTIAL",
        f"extraction has not finished (phase: {phase}); wait for it or `ds2 resume {output_dir}`",
        where=str(output_dir / ANALYSIS_SUBDIR / RULES_RESULT_FILENAME),
    )


def run_group(
    *,
    source: Path,
    output_dir: Path,
    cfg: Config,
    runner: Runner,
    journal: Journal,
    budgets: Budgets,
    state: RunStateDoc,
) -> GroupOutcome:
    """Stage B. Reads analysis/rules_result.json, writes GROUPINGS.json."""
    out = GroupOutcome()
    analysis = output_dir / ANALYSIS_SUBDIR
    try:
        catalog = load_catalog(output_dir)
    except (OSError, ValueError):
        out.findings.append(
            error(
                "E_CONFIG",
                f"{RULES_RESULT_FILENAME} is missing or unreadable; run extract first",
                where=str(analysis / RULES_RESULT_FILENAME),
            )
        )
        return out
    if (partial := partial_finding(catalog, output_dir)) is not None:
        out.findings.append(partial)
        return out
    rules = catalog.confirmed
    all_ids = [r.ruleId for r in rules if r.ruleId]
    if not all_ids:
        out.findings.append(error("E_CONFIG", "the catalog has no confirmed rules to group"))
        return out

    by_id = {r.ruleId: r for r in rules}

    # -- B0: the setup/scaffolding selection (the FIRST logical set)
    bootstrap_group: Grouping | None = None
    if budgets.can_spawn(1):
        payload, _ = run_keyed(
            runner,
            bootstrap_call(rules, catalog.dataObjects, source, cfg),
            journal=journal,
            budgets=budgets,
            retries=cfg.runner.retries,
        )
        if isinstance(payload, BootstrapSelection) and payload.ruleIds:
            chosen = [rid for rid in payload.ruleIds if rid in by_id]
            dropped = len(payload.ruleIds) - len(chosen)
            if dropped:
                out.findings.append(
                    warning(
                        "W_GROUP_FALLBACK",
                        f"bootstrap selection named {dropped} unknown rule id(s); ignored",
                    )
                )
            if chosen:
                bootstrap_group = Grouping(
                    name="Initial setup and scaffolding",
                    slug=_setup_slug(catalog.system),
                    rationale=payload.rationale or "Rules needed to scaffold the system before features.",
                    capability="platform/foundation",
                    ruleIds=chosen,
                    bootstrap=True,
                )
    else:
        out.findings.append(warning("W_BUDGET_TRUNCATED", "bootstrap selection skipped: budget exhausted"))

    pool = [r for r in rules if not (bootstrap_group and r.ruleId in bootstrap_group.ruleIds)]

    # -- capability groups over the remainder
    groups: list[Grouping] = []
    if pool:
        prior: list[str] = []
        for batch in chunked(pool, GROUP_CHUNK):
            if not budgets.can_spawn(1):
                out.findings.append(
                    warning("W_BUDGET_TRUNCATED", "a grouping call no longer fits the budget")
                )
                break
            payload, _ = run_keyed(
                runner,
                group_call(batch, source, cfg, prior=prior),
                journal=journal,
                budgets=budgets,
                retries=cfg.runner.retries,
            )
            if isinstance(payload, GroupingsChunk):
                groups.extend(payload.groups)
                prior.extend(g.name for g in payload.groups)

    combined = ([bootstrap_group] if bootstrap_group else []) + groups

    # -- verify, repair (bounded), then fall back mechanically
    violations = verify_partition(combined, all_ids, expect_bootstrap=bootstrap_group is not None)
    attempts = 0
    while violations and attempts < REPAIR_ATTEMPTS and budgets.can_spawn(1) and pool:
        attempts += 1
        payload, _ = run_keyed(
            runner,
            group_call(pool, source, cfg, prior=[], feedback="\n".join(f"- {v}" for v in violations)),
            journal=journal,
            budgets=budgets,
            retries=cfg.runner.retries,
        )
        if isinstance(payload, GroupingsChunk):
            groups = payload.groups
            combined = ([bootstrap_group] if bootstrap_group else []) + groups
            violations = verify_partition(combined, all_ids, expect_bootstrap=bootstrap_group is not None)

    fallback_applied = False
    if violations:
        fixed, notes = _fallback_with_rules(combined, all_ids, by_id)
        for note in notes:
            out.findings.append(warning("W_GROUP_FALLBACK", note))
        if notes:
            fallback_applied = True
        combined = fixed
        violations = verify_partition(combined, all_ids, expect_bootstrap=bootstrap_group is not None)

    groupings = GroupingsFile(
        groups=combined,
        verification=PartitionCheck(
            ok=not violations,
            violations=violations,
            attempts=attempts,
            fallbackApplied=fallback_applied,
        ),
    )
    write_text_atomic(analysis / GROUPINGS_FILENAME, groupings.model_dump_json(indent=1, by_alias=True))

    state.group.status = StageStatus.DONE
    state.group.counts = {
        "groups": len(groupings.groups),
        "bootstrapRules": len(bootstrap_group.ruleIds) if bootstrap_group else 0,
        "violations": len(violations),
    }
    state.group.artifacts = [GROUPINGS_FILENAME]
    journal.append_stage("group", "done", groups=len(groupings.groups))
    out.groupings = groupings
    return out


def _setup_slug(system: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", system.strip().casefold()).strip("-")
    return f"{slug or 'system'}-setup"


def _fallback_with_rules(
    groups: list[Grouping], all_ids: list[str], by_id: dict[str, RuleCard]
) -> tuple[list[Grouping], list[str]]:
    """The mechanical fallback, with the catalog's category map in reach."""
    category_of = {rid: rule.category for rid, rule in by_id.items()}
    clean: list[Grouping] = []
    notes: list[str] = []
    for group in groups:
        kept = [rid for rid in group.ruleIds if rid in category_of]
        dropped = len(group.ruleIds) - len(kept)
        if dropped:
            notes.append(f"{group.slug}: dropped {dropped} unknown rule id(s)")
        if kept:
            clean.append(group.model_copy(update={"ruleIds": kept}))

    merged: list[Grouping] = []
    for group in clean:
        if len(group.ruleIds) >= 2:
            merged.append(group)
            continue
        categories = {category_of[rid] for rid in group.ruleIds}
        target = max(
            (g for g in merged if {category_of[r] for r in g.ruleIds} & categories),
            key=lambda g: len(g.ruleIds),
            default=None,
        )
        if target is not None:
            target.ruleIds.extend(group.ruleIds)
            notes.append(f"singleton {group.slug} merged into {target.slug}")
        else:
            merged.append(group)  # nowhere to merge; the violation stays on record

    seen = {rid for group in merged for rid in group.ruleIds}
    pools: dict[str, Grouping] = {}
    for rid in all_ids:
        if rid in seen:
            continue
        category = category_of.get(rid, "Misc")
        slug = f"misc-{re.sub(r'[^a-z0-9]+', '-', category.casefold()).strip('-')}"
        if slug not in pools:
            pools[slug] = Grouping(
                name=f"Miscellaneous {category}", slug=slug, capability=f"misc/{slug}", ruleIds=[]
            )
            merged.append(pools[slug])
        pools[slug].ruleIds.append(rid)
    if seen != set(all_ids):
        notes.append(f"{len(all_ids) - len(seen)} unassigned rule(s) placed into misc groups")

    bootstraps = [g for g in merged if g.bootstrap]
    rest = [g for g in merged if not g.bootstrap]
    return [*bootstraps, *rest], notes
