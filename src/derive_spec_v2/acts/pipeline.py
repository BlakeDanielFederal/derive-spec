"""`ds2 acts draft`: the runner drafts each confirmed rule's act as data (D1, D2, D8).

One read-only, schema-validated, journaled call per batch of rules; ds2 checks
each drafted act mechanically, stores what passes in ``analysis/acts.json``,
and writes the run-level check set a harness can run on legacy alone before
any change exists. Runners never write files.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from derive_spec_v2.acts import (
    ACTS_FILENAME,
    ANALYSIS_SUBDIR,
    LEGACY_CHECK_SUBDIR,
    acts_path,
    write_acts,
)
from derive_spec_v2.acts.checks import check_act, check_mutation
from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import Config
from derive_spec_v2.extract.catalog import rule_ref
from derive_spec_v2.extract.excerpt import cited_excerpt
from derive_spec_v2.extract.pipeline import _rule_block
from derive_spec_v2.findings import Finding, warning
from derive_spec_v2.models.acts import ACTS_INTERFACE, Act, ActsFile, DraftedAct, DraftedActs, stored
from derive_spec_v2.models.reset import ResetFile
from derive_spec_v2.models.rules import RuleCard, RuleCatalog
from derive_spec_v2.models.state import ActsState, RunStateDoc
from derive_spec_v2.prompts import render, untrusted_block
from derive_spec_v2.reconcile import catalog_scenario
from derive_spec_v2.runner import run_keyed
from derive_spec_v2.runner.base import Runner, RunnerCall, RunnerUnavailable
from derive_spec_v2.state import STATE_DIRNAME, Journal
from derive_spec_v2.textio import one_line, write_text_atomic

TEMPLATE = "draft_acts"
LEGACY_CHECK_CHANGE = "legacy-check"
REFERENCE_SYNTAX = "{{name}}"  # how a step names a captured value or a parameter


def draft_call(rules: list[RuleCard], source: Path, cfg: Config) -> RunnerCall:
    blocks = "\n\n".join(
        _rule_block(rule, full=True, excerpt=cited_excerpt(source, rule.source)) for rule in rules
    )
    prompt = render(
        "draft_acts.md",
        untrusted=untrusted_block(),
        source=str(source),
        rules=blocks,
        reference=REFERENCE_SYNTAX,
    )
    first = rules[0].ruleId or rule_ref(rules[0])
    return RunnerCall(
        template=TEMPLATE,
        prompt=prompt,
        inputs={"rules": [rule_ref(rule) for rule in rules], "interface": ACTS_INTERFACE},
        cwd=source,
        schema_model=DraftedActs,
        read_only=True,
        label=f"acts:{first}",
        phase="acts",
        timeout_s=cfg.runner.timeout_s,
    )


@dataclass
class DraftOutcome:
    acts: dict[str, dict[str, Any]] = field(default_factory=dict)  # key -> stored entry, catalog order
    counts: dict[str, int] = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)
    written: list[Path] = field(default_factory=list)
    stopped: RunnerUnavailable | None = None  # the runner went away: answered batches are still written
    reset: ResetFile | None = None  # the reset's table list, when its call answered (D2)


def _batches(rules: list[RuleCard], size: int) -> list[list[RuleCard]]:
    return [rules[i : i + size] for i in range(0, len(rules), size)]


def _settle(batch: list[RuleCard], reply: DraftedActs, source: Path, outcome: DraftOutcome) -> None:
    """Apply the mechanical checks to one reply's acts (D5): a failing act is dropped
    alone, a failing mutation is dropped and its act kept."""
    by_ref: dict[str, RuleCard] = {}
    for rule in batch:
        by_ref[rule_ref(rule)] = rule
        by_ref[rule.ruleId or ""] = rule
    seen: set[str] = set()
    for drafted in reply.acts:
        rule = by_ref.get(drafted.ruleRef.strip())
        if rule is None or not rule.ruleId or rule.ruleId in seen:
            continue  # an act for a rule the call did not ask about, or a repeat: ignored
        seen.add(rule.ruleId)
        _settle_one(rule, drafted, source, outcome)
    for rule in batch:
        if rule.ruleId and rule.ruleId not in seen:
            outcome.findings.append(
                warning("W_ACT_MISSING", "the drafting reply held no act for this rule", element=rule.ruleId)
            )


def _settle_one(rule: RuleCard, drafted: DraftedAct, source: Path, outcome: DraftOutcome) -> None:
    key = rule.ruleId or ""
    body = drafted.model_dump(exclude={"ruleRef"}, by_alias=True)
    act = Act(key=key, **body)
    if act.hand.strip():
        outcome.acts[key] = stored(act)
        outcome.findings.append(
            warning("W_ACT_HAND", f"needs a hand-written act: {one_line(act.hand, 200)}", element=key)
        )
        return
    problem = check_act(act, key)
    if problem:
        outcome.findings.append(warning("W_ACT_REJECTED", f"not stored — {problem}", element=key))
        return
    problem = check_mutation(act, rule, source)
    if problem:
        outcome.findings.append(
            warning("W_ACT_MUTANT_DROPPED", f"the mutation was dropped — {problem}", element=key)
        )
        act = act.model_copy(update={"mutation": None, "noMutationReason": f"dropped: {problem}"})
    outcome.acts[key] = stored(act)


def _counts(rules: list[RuleCard], outcome: DraftOutcome) -> dict[str, int]:
    drafted = [entry for entry in outcome.acts.values() if entry.get("steps")]
    return {
        "rules": len(rules),
        "drafted": len(drafted),
        "hand": sum(1 for entry in outcome.acts.values() if not entry.get("steps")),
        "missing": len(rules) - len(outcome.acts),
        "rejected": sum(1 for finding in outcome.findings if finding.code == "W_ACT_REJECTED"),
        "mutations": sum(1 for entry in drafted if entry.get("mutation")),
        "cases": sum(len(entry.get("cases", [])) for entry in drafted),
    }


def check_set_dir(output_dir: Path) -> Path:
    """The run-level check set: shaped like a change directory, so the one harness reads it."""
    return output_dir / ANALYSIS_SUBDIR / LEGACY_CHECK_SUBDIR


def _write_outputs(
    output_dir: Path, state: RunStateDoc, catalog: RuleCatalog, rules: list[RuleCard], outcome: DraftOutcome
) -> None:
    from derive_spec_v2.models.reset import load_reset
    from derive_spec_v2.parity import (
        PARITY_DIRNAME,
        install_harness,
        install_reset,
        recorded_databases,
        recorded_interface,
        seed_text,
    )

    acts = ActsFile(runId=state.runId, acts=outcome.acts)
    outcome.written.append(write_acts(acts_path(output_dir), acts))
    parity_dir = check_set_dir(output_dir) / PARITY_DIRNAME
    scenarios = {
        "change": LEGACY_CHECK_CHANGE,
        "system": state.system,
        "scenarios": [catalog_scenario(rule) for rule in rules],
    }
    scenarios_path = parity_dir / "scenarios.json"
    write_text_atomic(scenarios_path, json.dumps(scenarios, indent=1))
    outcome.written.append(scenarios_path)
    outcome.written.append(write_acts(parity_dir / ACTS_FILENAME, acts))
    seed_path = parity_dir / "seed.sql"
    write_text_atomic(seed_path, seed_text(LEGACY_CHECK_CHANGE, list(catalog.dataObjects)))
    outcome.written.append(seed_path)
    declared, _ = recorded_interface(output_dir)
    if declared is not None and declared != ACTS_INTERFACE:
        outcome.findings.append(
            warning(
                "W_ACTS_IGNORED",
                f"the workspace declares parity.interface: {declared}; drafted acts are {ACTS_INTERFACE} "
                "acts, so the harness set was left as it is",
                where=str(output_dir),
            )
        )
        return
    home = output_dir / STATE_DIRNAME / PARITY_DIRNAME
    harness = install_harness(home, ACTS_INTERFACE)
    outcome.written.extend(harness.written)
    outcome.findings.extend(harness.findings)
    # the generated reset (add-database-reset-and-act-checks D5, D7): needs drafted tables
    # and a declared database; an edited align.py is kept
    databases, refused = recorded_databases(output_dir)
    outcome.findings.extend(refused)
    reset = install_reset(
        home, outcome.reset if outcome.reset is not None else load_reset(output_dir), databases
    )
    outcome.written.extend(reset.written)
    outcome.findings.extend(reset.findings)


def _draft_reset(
    source: Path,
    output_dir: Path,
    cfg: Config,
    runner: Runner,
    journal: Journal,
    budgets: Budgets,
    state: RunStateDoc,
    catalog: RuleCatalog,
    outcome: DraftOutcome,
) -> None:
    """One more call: the database tables a reset empties (D2), checked against the
    mined source (D3) and stored in ``analysis/reset.json``. An outage stops the
    command resumable like an act call; a budget stop or an exhausted call is
    ``W_RESET_MISSING``."""
    from derive_spec_v2.acts.reset import reset_call, settle_reset
    from derive_spec_v2.models.reset import ResetTables, write_reset
    from derive_spec_v2.sites import SitesContext, mined_files

    if not budgets.can_spawn():
        outcome.findings.append(
            warning("W_RESET_MISSING", "the budget ran out before the reset call; align.py is not generated")
        )
        return
    try:
        reply, _findings = run_keyed(
            runner,
            reset_call(catalog, source, cfg),
            journal=journal,
            budgets=budgets,
            retries=cfg.runner.retries,
        )
    except RunnerUnavailable as exc:
        outcome.stopped = exc
        return
    mined = mined_files(SitesContext(output_dir=output_dir, state=state, catalog=catalog))
    reset, findings = settle_reset(
        reply if isinstance(reply, ResetTables) else None, state.runId, source, mined
    )
    outcome.findings.extend(findings)
    if reset is not None:
        outcome.reset = reset
        outcome.written.append(write_reset(output_dir, reset))


def run_draft(
    *,
    source: Path,
    output_dir: Path,
    cfg: Config,
    runner: Runner,
    journal: Journal,
    budgets: Budgets,
    state: RunStateDoc,
    catalog: RuleCatalog,
) -> DraftOutcome:
    """Draft, check and store an act per confirmed rule. A budget stop or an exhausted
    call leaves a recorded gap; a runner outage writes what was answered and is
    returned as ``stopped`` (the caller exits 2; a re-run replays the journal)."""
    outcome = DraftOutcome()
    rules = [rule for rule in catalog.confirmed if rule.ruleId]
    drafted: dict[str, dict[str, Any]] = {}
    for index, batch in enumerate(_batches(rules, cfg.acts.batch_size)):
        if not budgets.can_spawn():
            left = [rule for b in _batches(rules, cfg.acts.batch_size)[index:] for rule in b]
            outcome.findings.append(
                warning(
                    "W_BUDGET_TRUNCATED",
                    f"act drafting stopped: the budget ran out with {len(left)} rule(s) left",
                )
            )
            outcome.findings.extend(
                warning("W_ACT_MISSING", "skipped: the budget ran out", element=rule.ruleId) for rule in left
            )
            break
        try:
            reply, _findings = run_keyed(
                runner,
                draft_call(batch, source, cfg),
                journal=journal,
                budgets=budgets,
                retries=cfg.runner.retries,
            )
        except RunnerUnavailable as exc:
            outcome.stopped = exc
            break
        if not isinstance(reply, DraftedActs):
            for rule in batch:
                outcome.findings.append(
                    warning("W_ACT_MISSING", "the drafting call returned no valid reply", element=rule.ruleId)
                )
            continue
        _settle(batch, reply, source, outcome)
    if outcome.stopped is None:
        _draft_reset(source, output_dir, cfg, runner, journal, budgets, state, catalog, outcome)
    # catalog order, whatever order the replies listed them in
    for rule in rules:
        if rule.ruleId in outcome.acts:
            drafted[rule.ruleId] = outcome.acts[rule.ruleId]
    outcome.acts = drafted
    outcome.counts = _counts(rules, outcome)
    if outcome.reset is not None:
        outcome.counts["tables"] = len(outcome.reset.tables)
        outcome.counts["tablesDropped"] = len(outcome.reset.dropped)
    _write_outputs(output_dir, state, catalog, rules, outcome)
    complete = outcome.stopped is None and outcome.counts["missing"] == 0
    state.acts = ActsState(status="done" if complete else "partial", counts=outcome.counts)
    return outcome


__all__ = ["LEGACY_CHECK_CHANGE", "TEMPLATE", "DraftOutcome", "check_set_dir", "draft_call", "run_draft"]
