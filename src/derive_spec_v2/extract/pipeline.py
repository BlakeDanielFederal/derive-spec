"""Stage A — Method-A business-rule extraction, orchestrated.

The port of the plugin's extract-rules workflow: sharded per-module extractors
(or whole-estate lens rounds on tiny estates), per-rule citation referees,
conservative consolidation, the two-judge P0 panel, a DTO catalog. Every agent
turn is a ``run_keyed`` runner call; the plugin's >12-shard human gate is an
automatic sequential-part slice; every failure degrades to a recorded gap.
The orchestrator is the only writer — and it only ever writes under the output
directory.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import Config
from derive_spec_v2.extract.catalog import Catalog, renderer_sort_key, rule_ref
from derive_spec_v2.extract.excerpt import cited_excerpt
from derive_spec_v2.extract.render import (
    BUSINESS_RULES_FILENAME,
    DATA_OBJECTS_FILENAME,
    write_rendered,
)
from derive_spec_v2.extract.shards import (
    SKIP_DIRS,
    SOURCE_EXT,
    Shard,
    ShardResult,
    build_shards,
    count_lines,
)
from derive_spec_v2.findings import Finding, error, warning
from derive_spec_v2.gitinfo import head_commit
from derive_spec_v2.models.rules import (
    ComplianceVerdict,
    ComplianceVerdicts,
    ConsolidateGroups,
    DataObjectsResult,
    ExtractorResult,
    ExtractProgress,
    P0Judgement,
    Phase,
    RefereeBatch,
    RuleCard,
    RuleCatalog,
    UnverifiedRule,
)
from derive_spec_v2.models.state import RunStateDoc, SourceSnapshot, StageStatus
from derive_spec_v2.prompts import render, untrusted_block
from derive_spec_v2.runner import Runner, RunnerCall, RunnerUnavailable, run_keyed
from derive_spec_v2.state import Journal, StateStore
from derive_spec_v2.textio import fence, one_line, sha256_text, write_text_atomic
from derive_spec_v2.util import chunked

ANALYSIS_SUBDIR = "analysis"
MODULES_FILENAME = "extract-rules.modules.json"
RULES_RESULT_FILENAME = "rules_result.json"
TOPOLOGY_FILENAME = "topology.json"

CONSOLIDATE_MIN = 12
CONSOLIDATE_CHUNK = 150

LENSES: tuple[tuple[str, str], ...] = (
    (
        "calculations",
        "Find every formula, rate, threshold, rounding rule and computed value. "
        "Find the constants; show the arithmetic; cite the lines that do the math.",
    ),
    (
        "validations",
        "Find every validation, eligibility check, guard and reject path. "
        "What is checked, what is rejected, and the exact failure condition.",
    ),
    (
        "lifecycle",
        "Find every status field, state machine and lifecycle transition, and where "
        "records are created, updated and retired.",
    ),
)


# ---------------------------------------------------------------------------
# source snapshot


def snapshot_source(source: Path) -> SourceSnapshot:
    """Cheap staleness manifest: repo-relative path + size for every source
    file, hashed; LOC summed. Content hashing is deliberately out — a resume
    compares shape, not bytes. The fingerprint walks directories in name order,
    so two copies of one tree that list their directories differently
    fingerprint the same (an already-sorted walk hashes as it always did). The
    filesystem's own listing order — what runs before the sort recorded — is
    kept beside it when it differs, so those runs stay comparable (D29)."""
    listed: list[tuple[str, str]] = []  # (repo-relative path, entry), in listing order
    files = 0
    loc = 0
    for root, dirs, names in os.walk(source):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        for name in sorted(names):
            if Path(name).suffix.lower() not in SOURCE_EXT:
                continue
            path = Path(root) / name
            try:
                size = path.stat().st_size
            except OSError:
                continue
            files += 1
            loc += count_lines(str(path)) or 0
            rel = path.relative_to(source).as_posix()
            listed.append((rel, f"{rel}:{size}"))
    walked = sha256_text("\n".join(entry for _rel, entry in listed))
    ordered = sha256_text("\n".join(entry for _rel, entry in sorted(listed, key=_sorted_walk_key)))
    commit, dirty = head_commit(source)
    return SourceSnapshot(
        files=files,
        loc=loc,
        manifestSha=ordered,
        legacyManifestSha="" if walked == ordered else walked,
        commit=commit,
        dirty=dirty,
    )


def _sorted_walk_key(item: tuple[str, str]) -> tuple[tuple[int, str], ...]:
    """Where a top-down walk in name order meets a file: a directory's own files
    (by name) come before its subdirectories (by name)."""
    *dirs, name = item[0].split("/")
    return (*((1, d) for d in dirs), (0, name))


# ---------------------------------------------------------------------------
# prompt/call builders


def _rule_block(rule: RuleCard, *, full: bool = False, excerpt: str | None = None) -> str:
    lines = [
        f"ruleRef: {rule_ref(rule)}",
        f"name: {rule.name}",
        f"category: {rule.category} / priority: {rule.priority}",
        f"source: {rule.source}",
        *([f"anchor: {rule.anchor}"] if rule.anchor else []),
        f"plainEnglish: {rule.plainEnglish}",
        f"given: {rule.given}",
        f"when: {rule.when}",
        f"then: {rule.then}",
    ]
    if full:
        if rule.parameters:
            lines.append(f"parameters: {rule.parameters}")
        if rule.edgeCases:
            lines.append(f"edgeCases: {'; '.join(rule.edgeCases)}")
        if rule.suspectedDefect:
            lines.append(f"suspectedDefect: {rule.suspectedDefect}")
        lines.append(f"confidence: {rule.confidence}")
        if rule.smeQuestion:
            lines.append(f"smeQuestion: {rule.smeQuestion}")
    if excerpt is not None:  # the cited lines, read by ds2 (D4); inside the fence: mined text is data
        lines += ["cited lines:", excerpt]
    return fence("RULE", "\n".join(lines))


def _call(
    template: str,
    prompt: str,
    inputs: dict[str, Any],
    source: Path,
    cfg: Config,
    schema_model: type | None,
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
        phase="extract",
        timeout_s=cfg.runner.timeout_s,
    )


def extractor_call(shard: Shard, source: Path, cfg: Config) -> RunnerCall:
    file_list = "\n".join(f"- `{f}`" for f in shard.files)
    prompt = render(
        "extract_module.md",
        untrusted=untrusted_block(),
        label=shard.name,
        domain=shard.domain or "unassigned",
        source=str(source),
        file_list=file_list,
    )
    return _call(
        "extract_module",
        prompt,
        {"shard": shard.name, "files": shard.files},
        source,
        cfg,
        ExtractorResult,
        f"extract:{shard.name}",
    )


def lens_call(
    lens: str, brief: str, round_number: int, files: list[str], already: list[str], source: Path, cfg: Config
) -> RunnerCall:
    file_list = "\n".join(f"- `{f}`" for f in files)
    # names from earlier replies: one line each, fenced (D4)
    already_list = (
        fence("CATALOG", "\n".join(f"- {one_line(name)}" for name in already[-200:]))
        if already
        else "- (nothing yet)"
    )
    prompt = render(
        "extract_lens.md",
        untrusted=untrusted_block(),
        lens=lens,
        lens_brief=brief,
        source=str(source),
        file_list=file_list,
        already=already_list,
    )
    return _call(
        "extract_lens",
        prompt,
        {"lens": lens, "round": round_number, "files": files},
        source,
        cfg,
        ExtractorResult,
        f"extract:{lens}:{round_number}",
    )


def referee_call(rules: list[RuleCard], source: Path, cfg: Config) -> RunnerCall:
    blocks = "\n\n".join(_rule_block(rule, excerpt=cited_excerpt(source, rule.source)) for rule in rules)
    prompt = render("referee.md", untrusted=untrusted_block(), source=str(source), rules=blocks)
    return _call(
        "referee", prompt, {"refs": [rule_ref(r) for r in rules]}, source, cfg, RefereeBatch, "referee"
    )


def consolidate_call(chunk: list[RuleCard], source: Path, cfg: Config) -> RunnerCall:
    numbered = "\n".join(
        f"{i}. {one_line(rule.name)} ({rule.source})" for i, rule in enumerate(chunk, start=1)
    )
    prompt = render("consolidate.md", untrusted=untrusted_block(), rules=fence("CATALOG", numbered))
    return _call(
        "consolidate",
        prompt,
        {"chunk": [rule.ruleId or rule.name for rule in chunk]},
        source,
        cfg,
        ConsolidateGroups,
        "consolidate",
    )


P0_COMPLIANCE_BATCH = 32  # cards per compliance call: a safety cap, not a knob (D1)


def compliance_call(rules: list[RuleCard], source: Path, cfg: Config) -> RunnerCall:
    """Judge ONE (compliance) over every P0 card at once: the judge reads no code, so
    one prompt carries them all, fenced and numbered like consolidation (D1, D2)."""
    blocks = "\n\n".join(_rule_block(rule, full=True) for rule in rules)
    prompt = render("p0_compliance.md", untrusted=untrusted_block(), rules=blocks)
    return _call(
        "p0_compliance",
        prompt,
        {"rules": [rule_ref(r) for r in rules], "judge": 1},
        source,
        cfg,
        ComplianceVerdicts,
        "p0:compliance",
    )


def fidelity_call(rule: RuleCard, source: Path, cfg: Config) -> RunnerCall:
    """Judge TWO (fidelity) on one surviving P0 card, with its cited lines embedded (D3, D4)."""
    prompt = render(
        "p0_fidelity.md",
        untrusted=untrusted_block(),
        rule=_rule_block(rule, full=True, excerpt=cited_excerpt(source, rule.source)),
        source=str(source),
    )
    return _call(
        "p0_fidelity",
        prompt,
        {"rule": rule_ref(rule), "judge": 2},
        source,
        cfg,
        P0Judgement,
        f"p0:{rule.name}:j2",
    )


def dto_call(rule_names: list[str], source: Path, cfg: Config) -> RunnerCall:
    prompt = render(
        "data_objects.md",
        untrusted=untrusted_block(),
        source=str(source),
        rule_names=fence("CATALOG", "\n".join(f"- {one_line(name)}" for name in rule_names))
        if rule_names
        else "- (none)",
    )
    return _call(
        "data_objects", prompt, {"rules": rule_names}, source, cfg, DataObjectsResult, "data-objects"
    )


def _one(call: RunnerCall, runner: Runner, journal: Journal, budgets: Budgets, cfg: Config) -> Any:
    payload, _findings = run_keyed(runner, call, journal=journal, budgets=budgets, retries=cfg.runner.retries)
    return payload


def _run_parallel(
    calls: list[RunnerCall], runner: Runner, journal: Journal, budgets: Budgets, cfg: Config
) -> list[Any]:
    """Ordered parallel barrier: results by submit index, never completion
    order, so spawn order stays a pure function of the inputs (resume)."""
    if len(calls) <= 1 or cfg.runner.max_parallel <= 1:
        return [_one(call, runner, journal, budgets, cfg) for call in calls]
    with ThreadPoolExecutor(max_workers=cfg.runner.max_parallel) as pool:
        futures = [pool.submit(_one, call, runner, journal, budgets, cfg) for call in calls]
        try:
            return [future.result() for future in futures]
        except RunnerUnavailable:
            # the runner is down: drop the queued siblings (in-flight ones see
            # the halt before their next attempt) and let the stage stop
            pool.shutdown(wait=False, cancel_futures=True)
            raise


# ---------------------------------------------------------------------------
# orchestration


@dataclass
class ExtractOutcome:
    catalog: RuleCatalog | None = None
    findings: list[Finding] = field(default_factory=list)
    snapshot: SourceSnapshot | None = None
    shards: list[Shard] = field(default_factory=list)
    mode: str = ""


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass
class _Live:
    """What a mid-run checkpoint says beyond the catalog itself: phase counters,
    the mined file list, and the one-time flip of the stage status to
    ``running``. Written after every barrier, atomically; the pipeline never
    reads a checkpoint back (resume rebuilds the catalog from the journal)."""

    catalog: Catalog
    analysis: Path
    budgets: Budgets
    state: RunStateDoc
    store: StateStore
    shards_total: int
    shards_done: int = 0
    round: int = 0
    p0_total: int = 0
    p0_judged: int = 0
    mined: list[str] = field(default_factory=list)

    def mine(self, files: Iterable[str]) -> None:
        seen = set(self.mined)
        for path in files:
            if path not in seen:
                self.mined.append(path)
                seen.add(path)

    def progress(self, phase: Phase) -> ExtractProgress:
        catalog = self.catalog
        return ExtractProgress(
            phase=phase,
            round=self.round,
            shardsDone=self.shards_done,
            shardsTotal=self.shards_total,
            candidates=catalog.candidates,
            confirmed=len(catalog.confirmed),
            rejected=len(catalog.rejected),
            unverified=len(catalog.unverified),
            p0Judged=self.p0_judged,
            p0Total=self.p0_total,
            minedFiles=list(self.mined),
            calls=self.budgets.run_calls,  # replayed calls included (resume)
            costUsd=round(self.budgets.run_cost_usd, 4),
            updatedAt=_now(),
        )

    def checkpoint(self, phase: Phase) -> None:
        """Write the partial catalog (no ids, pending candidates, progress)."""
        snapshot = self.catalog.to_checkpoint(self.progress(phase))
        write_text_atomic(
            self.analysis / RULES_RESULT_FILENAME, snapshot.model_dump_json(indent=1, by_alias=True)
        )
        if self.state.extract.status is not StageStatus.RUNNING:
            self.state.extract.status = StageStatus.RUNNING
            self.store.save(self.state)


def run_extract(
    *,
    source: Path,
    output_dir: Path,
    cfg: Config,
    runner: Runner,
    journal: Journal,
    budgets: Budgets,
    state: RunStateDoc,
) -> ExtractOutcome:
    """Stage A. Returns the outcome; writes only under output_dir."""
    out = ExtractOutcome()
    analysis = output_dir / ANALYSIS_SUBDIR
    analysis.mkdir(parents=True, exist_ok=True)
    if state.extract.status is not StageStatus.DONE:
        # a fresh or unfinished extraction: an earlier run's cards (ids) and modules
        # file never sit beside this run's checkpoints — cards exist only at completion
        for stale in (BUSINESS_RULES_FILENAME, DATA_OBJECTS_FILENAME, MODULES_FILENAME):
            (analysis / stale).unlink(missing_ok=True)

    snapshot = snapshot_source(source)
    out.snapshot = snapshot
    started = state.sourceSnapshot.manifestSha
    if not started:
        state.sourceSnapshot = snapshot  # the run-start fingerprint: kept for the run's life
    elif not state.sourceSnapshot.same_source(snapshot):
        # compared on every invocation, never re-recorded: a resume replays answers
        # about the tree the run started on, so the warning holds until a new run
        out.findings.append(
            warning(
                "W_SOURCE_CHANGED",
                f"the source tree changed since this run started (fingerprint {started[:12]}… → "
                f"{snapshot.manifestSha[:12]}…); verdicts may be stale — a new run (another "
                "--output, or --force) mines the current tree",
                where=str(source),
            )
        )

    topology = _load_topology(analysis)
    try:
        shard_result: ShardResult = build_shards(
            str(source), pattern=cfg.extract.module_pattern, topology=topology
        )
    except ValueError as exc:
        out.findings.append(error("E_SOURCE_MISSING", str(exc), where=str(source)))
        return out
    out.shards = shard_result.shards
    if not shard_result.shards:
        out.findings.append(error("E_NO_SHARDS", "sharding matched no source files; nothing to extract"))
        return out
    if len(shard_result.shards) > cfg.budgets.shard_cap:
        out.findings.append(
            error(
                "E_SHARD_CAP",
                f"{len(shard_result.shards)} shards exceed the cap of {cfg.budgets.shard_cap}; "
                "raise budgets.shard_cap or slice with a module pattern",
            )
        )
        return out

    mode = "lenses" if shard_result.tiny_estate and topology is None else "modules"
    out.mode = mode
    catalog = Catalog(system=state.system, mode=mode)
    live = _Live(
        catalog=catalog,
        analysis=analysis,
        budgets=budgets,
        state=state,
        store=StateStore(output_dir),
        shards_total=len(shard_result.shards),
    )

    if mode == "modules":
        write_text_atomic(
            analysis / MODULES_FILENAME,
            json.dumps([s.to_dict() for s in shard_result.shards], indent=1),
        )
        _extract_modules(live, shard_result, source, cfg, runner, journal, out)
    else:
        _extract_lenses(live, shard_result, source, cfg, runner, journal, out)

    _consolidate(live, source, cfg, runner, journal)
    _p0_panel(live, source, cfg, runner, journal, out)
    _catalog_data_objects(live, source, cfg, runner, journal)

    final = catalog.to_catalog()
    final.stats.calls = budgets.run_calls
    final.progress = live.progress("done")  # the mined list outlives the run: the tracker joins it
    out.catalog = final
    write_text_atomic(analysis / RULES_RESULT_FILENAME, final.model_dump_json(indent=1, by_alias=True))
    write_rendered(final, analysis)

    state.extract.status = StageStatus.DONE
    state.extract.mode = mode  # type: ignore[assignment]
    state.extract.counts = {
        "shards": len(shard_result.shards),
        "confirmed": len(final.confirmed),
        "p0": final.stats.p0,
        "rejected": len(final.rejected),
        "unverified": len(final.unverified),
        "folded": len(final.folded),
    }
    state.extract.artifacts = [
        *([MODULES_FILENAME] if mode == "modules" else []),
        RULES_RESULT_FILENAME,
        BUSINESS_RULES_FILENAME,
        DATA_OBJECTS_FILENAME,
    ]
    journal.append_stage("extract", "done", mode=mode, confirmed=len(final.confirmed))
    return out


def _load_topology(analysis: Path) -> dict[str, Any] | None:
    path = analysis / TOPOLOGY_FILENAME
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _extract_modules(
    live: _Live,
    shard_result: ShardResult,
    source: Path,
    cfg: Config,
    runner: Runner,
    journal: Journal,
    out: ExtractOutcome,
) -> None:
    catalog, budgets = live.catalog, live.budgets
    shards = shard_result.shards
    consumed = 0
    for batch in chunked(shards, cfg.extract.batch_size):
        consumed += len(batch)
        if not budgets.can_spawn(len(batch)):
            catalog.coverage.skippedModules.extend(s.name for s in shards[consumed - len(batch) :])
            _record_budget_truncation(
                catalog, out, f"{len(batch)} extractor call(s) no longer fit the budget"
            )
            return
        calls = [extractor_call(shard, source, cfg) for shard in batch]
        payloads = _run_parallel(calls, runner, journal, budgets, cfg)
        fresh: list[RuleCard] = []
        for shard, payload in zip(batch, payloads, strict=True):
            live.shards_done += 1
            if not isinstance(payload, ExtractorResult):
                catalog.coverage.failedModules.append(shard.name)
                out.findings.append(
                    error("E_RUNNER_FAILED", "extractor produced no usable reply", element=shard.name)
                )
                continue
            live.mine(shard.files)
            fresh.extend(catalog.absorb(payload.rules, payload.injectionSuspects))
        live.checkpoint("mining")
        _referee_fresh(live, fresh, source, cfg, runner, journal, out)


def _extract_lenses(
    live: _Live,
    shard_result: ShardResult,
    source: Path,
    cfg: Config,
    runner: Runner,
    journal: Journal,
    out: ExtractOutcome,
) -> None:
    catalog, budgets = live.catalog, live.budgets
    files = sorted({f for s in shard_result.shards for f in s.files})
    already: list[str] = []
    for round_number in range(1, cfg.extract.max_rounds + 1):
        if not budgets.can_spawn(len(LENSES)):
            _record_budget_truncation(catalog, out, f"lens round {round_number} no longer fits the budget")
            return
        calls = [lens_call(lens, brief, round_number, files, already, source, cfg) for lens, brief in LENSES]
        payloads = _run_parallel(calls, runner, journal, budgets, cfg)
        live.round = round_number
        fresh: list[RuleCard] = []
        for (lens, _brief), payload in zip(LENSES, payloads, strict=True):
            if not isinstance(payload, ExtractorResult):
                catalog.coverage.failedModules.append(f"lens:{lens}:{round_number}")
                out.findings.append(
                    error("E_RUNNER_FAILED", f"lens extractor produced no usable reply: {lens}", element=lens)
                )
                continue
            live.mine(files)  # a lens call reads the whole (tiny) estate
            live.shards_done = live.shards_total
            fresh.extend(catalog.absorb(payload.rules, payload.injectionSuspects))
            already.extend(f"{lens}: {rule.name}" for rule in payload.rules)
        catalog.rounds = round_number
        live.checkpoint("mining")
        _referee_fresh(live, fresh, source, cfg, runner, journal, out)
        if not fresh or len(fresh) < max(3, int(0.15 * len(catalog.confirmed))):
            break


def _referee_fresh(
    live: _Live,
    fresh: list[RuleCard],
    source: Path,
    cfg: Config,
    runner: Runner,
    journal: Journal,
    out: ExtractOutcome,
) -> None:
    catalog, budgets = live.catalog, live.budgets
    for rule_batch in chunked(fresh, cfg.extract.referee_batch_size):
        if not budgets.can_spawn(1):
            _record_budget_truncation(catalog, out, "referee call no longer fits the budget")
            for rule in rule_batch:
                catalog.unverified.append(
                    UnverifiedRule(
                        rule=rule.model_dump(mode="json", by_alias=True),
                        unverifiedReason="budget exhausted before verification",
                    )
                )
            catalog.drop_pending(rule_batch)
            continue
        payload = _one(referee_call(rule_batch, source, cfg), runner, journal, budgets, cfg)
        verdicts = payload.verdicts if isinstance(payload, RefereeBatch) else None
        if verdicts is None:
            out.findings.append(
                error(
                    "E_RUNNER_FAILED", "referee produced no usable reply", element=f"{len(rule_batch)} rules"
                )
            )
        catalog.fold_verdicts(rule_batch, verdicts or [])
        live.checkpoint("refereeing")


def _record_budget_truncation(catalog: Catalog, out: ExtractOutcome, detail: str) -> None:
    out.findings.append(warning("W_BUDGET_TRUNCATED", detail))
    if "budget exhausted" not in catalog.coverage.skippedPhases:
        catalog.coverage.skippedPhases.append("budget exhausted")


def _consolidate(
    live: _Live,
    source: Path,
    cfg: Config,
    runner: Runner,
    journal: Journal,
) -> None:
    catalog, budgets = live.catalog, live.budgets
    if len(catalog.confirmed) < CONSOLIDATE_MIN:
        return
    live.checkpoint("consolidating")
    ordered = sorted(catalog.confirmed, key=renderer_sort_key)
    for chunk in chunked(ordered, CONSOLIDATE_CHUNK):
        if not budgets.can_spawn(1):
            catalog.coverage.skippedPhases.append("consolidation (budget)")
            return
        payload = _one(consolidate_call(chunk, source, cfg), runner, journal, budgets, cfg)
        groups = payload.groups if isinstance(payload, ConsolidateGroups) else []
        catalog.apply_consolidation(chunk, groups)
        live.checkpoint("consolidating")


def _p0_panel(
    live: _Live,
    source: Path,
    cfg: Config,
    runner: Runner,
    journal: Journal,
    out: ExtractOutcome,
) -> None:
    """The two-judge panel (trim-redundant-extraction-checks D1–D3, D11): one compliance
    call over every P0 card, then a fidelity call for each card compliance kept at P0.
    A rule compliance demoted gets no fidelity read; `p0_judged` counts rules, not calls."""
    catalog, budgets = live.catalog, live.budgets
    p0_rules = [r for r in catalog.confirmed if r.priority == "P0"]
    if not p0_rules:
        return
    if any(label.startswith("p0:") and label.endswith(":j1") for label in journal.call_labels()):
        out.findings.append(
            warning(
                "W_PANEL_REKEYED",
                "this run's journal holds per-rule P0 compliance results from before the panel was "
                "batched; they are not reused and the panel runs again",
                element="p0-panel",
            )
        )
    live.p0_total = len(p0_rules)
    live.checkpoint("p0-panel")

    verdicts: dict[str, ComplianceVerdict] = {}
    for chunk in chunked(p0_rules, P0_COMPLIANCE_BATCH):
        if not budgets.can_spawn(1):
            break
        reply = _one(compliance_call(chunk, source, cfg), runner, journal, budgets, cfg)
        if isinstance(reply, ComplianceVerdicts):
            verdicts.update({v.ruleRef: v for v in reply.verdicts})
    live.checkpoint("p0-panel")

    for rule in p0_rules:
        compliance = verdicts.get(rule_ref(rule))
        if compliance is None or not compliance.p0Justified:
            catalog.apply_p0_panel(rule, compliance, None)  # unjudged, or demoted without a read
            live.p0_judged += 1
            continue
        fidelity = None
        if budgets.can_spawn(1):
            reply = _one(fidelity_call(rule, source, cfg), runner, journal, budgets, cfg)
            fidelity = reply if isinstance(reply, P0Judgement) else None
        catalog.apply_p0_panel(rule, compliance, fidelity)
        live.p0_judged += 1
        live.checkpoint("p0-panel")


def _catalog_data_objects(
    live: _Live,
    source: Path,
    cfg: Config,
    runner: Runner,
    journal: Journal,
) -> None:
    catalog, budgets = live.catalog, live.budgets
    if not budgets.can_spawn(1):
        catalog.coverage.skippedPhases.append("data-objects (budget)")
        return
    live.checkpoint("data-objects")
    payload = _one(dto_call([r.name for r in catalog.confirmed], source, cfg), runner, journal, budgets, cfg)
    if isinstance(payload, DataObjectsResult):
        catalog.dataObjects = payload.dataObjects
    else:
        catalog.coverage.skippedPhases.append("data-objects")
