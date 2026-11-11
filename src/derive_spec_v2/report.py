"""PIPELINE_REPORT.md — the human-readable record of one autonomous run."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from derive_spec_v2.findings import Finding, Level, render_findings
from derive_spec_v2.models.grouping import GroupingsFile
from derive_spec_v2.models.rules import RuleCatalog
from derive_spec_v2.models.state import RunStateDoc
from derive_spec_v2.textio import one_line, write_text_atomic

REPORT_FILENAME = "PIPELINE_REPORT.md"


GAP_ITEMS_SHOWN = 10


def _target_line(state: RunStateDoc) -> str:
    """Names the stack and says an architecture document was given, whichever was
    recorded; target-agnostic only when neither was."""
    stack = state.target.stack if state.target else None
    architecture = bool(state.target and state.target.architectureMd)
    if stack and architecture:
        return f"- target: {one_line(stack, 120)} (a target architecture document was given)"
    if stack:
        return f"- target: {one_line(stack, 120)}"
    if architecture:
        return "- target: a target architecture document was given (no stack named)"
    return "- target: not specified (setup package stays target-agnostic)"


def _gap_line(catalog: RuleCatalog) -> str | None:
    """Every recorded coverage gap, counted and named; None when there is none."""
    coverage = catalog.coverage
    gaps = [
        ("never attempted", coverage.skippedModules),
        ("extractor returned nothing", coverage.failedModules),
        ("dropped", coverage.droppedModules),
        ("phases cut short", coverage.skippedPhases),
        ("P0 unjudged", coverage.p0Unjudged),
    ]
    parts = []
    for label, items in gaps:
        if not items:
            continue
        shown = ", ".join(one_line(item, 80) for item in items[:GAP_ITEMS_SHOWN])
        more = ", …" if len(items) > GAP_ITEMS_SHOWN else ""
        parts.append(f"{len(items)} {label} ({shown}{more})")
    return "- coverage gaps: " + "; ".join(parts) if parts else None


def _recorded(entry: dict[str, str | None]) -> Finding:
    level: Level = "warning" if entry.get("level") == "warning" else "error"
    return Finding(
        level,
        entry.get("code") or "",
        entry.get("message") or "",
        element=entry.get("element"),
        where=entry.get("where"),
    )


def _findings_section(state: RunStateDoc) -> list[str]:
    """Every stage invocation's recorded findings. The run is called clean only when
    invocations were recorded and none of them reported a finding."""
    lines = ["## Findings", ""]
    reported = [invocation for invocation in state.invocations if invocation.findings]
    if not state.invocations:
        return [
            *lines,
            "None recorded: no stage invocation of this run has recorded its findings (one was "
            "stopped mid-stage, or the state was written before findings were recorded).",
            "",
        ]
    if not reported:
        return [*lines, "None — the run was clean.", ""]
    for invocation in reported:
        lines += [
            f"### `ds2 {one_line(invocation.command, 120)}` at {invocation.at} "
            f"({invocation.calls} runner call(s))",
            "",
            "```",
            render_findings([_recorded(entry) for entry in invocation.findings]),
            "```",
            "",
        ]
    return lines


def _repaired_line(by_template: dict[str, dict] | None, phase: str) -> str | None:
    """`- repaired calls: N (top schema errors: a, b)` over the templates of one phase (D5, D9)."""
    if not by_template:
        return None
    rows = [stats for stats in by_template.values() if stats.get("phase") == phase]
    if not rows:
        return None
    repaired = sum(int(s.get("repaired", 0)) for s in rows)
    errors: list[str] = []
    for stats in rows:
        for err in stats.get("topErrors", []):
            if err not in errors:
                errors.append(str(err))
    tail = f" (top schema errors: {', '.join(one_line(e, 40) for e in errors[:3])})" if errors else ""
    return f"- repaired calls: {repaired}{tail}"


def _words(counts: dict[str, int]) -> str:
    return ", ".join(f"{count} {word}" for word, count in counts.items())


def _evidence_section(acts: dict[str, Any]) -> list[str]:
    """Acts and current legacy evidence (only for a run with an acts store)."""
    kinds = acts.get("acts", {})
    lines = [
        "## Legacy evidence",
        "",
        f"- acts: {kinds.get('drafted', 0)} drafted, {kinds.get('hand', 0)} hand, "
        f"{kinds.get('none', 0)} missing",
        f"- legacy: {_words(acts.get('legacy', {}))}",
        f"- coverage: {_words(acts.get('coverage', {}))}",
        f"- mutation: {_words(acts.get('mutation', {}))}",
        f"- stale records: {acts.get('stale', 0)}",
        "",
    ]
    flagged = acts.get("flagged", [])
    if flagged:
        lines += ["Flagged (guards warn; they do not gate):", ""]
        for item in flagged:
            reason = one_line(item.get("reason", ""), 200)
            lines.append(
                f"- `{one_line(item['key'], 60)}` {item['kind']} `{item['result']}`"
                + (f" — {reason}" if reason else "")
            )
        lines.append("")
    return lines


def _sites_section(sites: dict[str, Any]) -> list[str]:
    """Decision-site totals (only for a run with an inventory)."""
    lines = [
        "## Decision sites",
        "",
        f"- {sites.get('open', 0)} open of {sites.get('sites', 0)} ({sites.get('cited', 0)} cited, "
        f"{sites.get('not-a-rule', 0)} not-a-rule)",
        f"- {sites.get('uninventoried', 0)} mined file(s) not inventoried",
    ]
    files = sites.get("files", [])[:5]
    if files:
        lines += ["- most open:"]
        for row in files:
            lines.append(f"  - `{one_line(row['file'], 120)}`: {row['open']} open of {row['sites']}")
    lines.append("")
    return lines


def render_report(
    *,
    state: RunStateDoc,
    catalog: RuleCatalog | None,
    groupings: GroupingsFile | None,
    by_template: dict[str, dict[str, Any]] | None = None,
    acts: dict[str, Any] | None = None,
    sites: dict[str, Any] | None = None,
) -> str:
    """The report from what the run recorded: the same text at the end of a run,
    from `ds2 report`, or from a resume over a finished run."""
    lines: list[str] = [f"# Pipeline Report — {one_line(state.system, 80)}", ""]
    lines += [
        f"- run: `{state.runId}` (created {state.created})",
        f"- source: `{state.source}`",
        f"- output: `{state.outputDir}`",
        f"- runner: `{state.runner}`" + (f" (model `{state.model}`)" if state.model else ""),
        _target_line(state),
        *([f"- module pattern: `{one_line(state.modulePattern, 120)}`"] if state.modulePattern else []),
        "",
    ]

    lines += ["## Source", ""]
    if state.sourceSnapshot:
        lines += [
            f"- {state.sourceSnapshot.files} source files, {state.sourceSnapshot.loc} lines "
            f"(manifest `{state.sourceSnapshot.manifestSha[:12]}…`)",
        ]
    if state.extract.counts:
        counts = state.extract.counts
        lines += [
            f"- {counts.get('shards', '?')} shards, mode `{state.extract.mode or '?'}`",
            "",
            "## Extraction",
            "",
            f"- confirmed: **{counts.get('confirmed', 0)}** "
            f"({counts.get('p0', 0)} P0), rejected: {counts.get('rejected', 0)}, "
            f"unverified: {counts.get('unverified', 0)}, folded: {counts.get('folded', 0)}",
        ]
        if (repaired := _repaired_line(by_template, "extract")) is not None:
            lines.append(repaired)
    if catalog is not None and catalog.partial and catalog.progress is not None:
        progress = catalog.progress
        cost = f", cost: ${progress.costUsd:.2f}" if progress.costUsd else ""
        lines += [
            "",
            f"## Extraction — partial (phase `{progress.phase}`, round {progress.round})",
            "",
            "This catalog is a mid-run checkpoint: rule ids are not assigned yet and "
            "`BUSINESS_RULES.md` is rendered only at completion.",
            "",
            f"- candidates: {progress.candidates}, confirmed: **{progress.confirmed}**, "
            f"rejected: {progress.rejected}, unverified: {progress.unverified}, "
            f"P0 judged: {progress.p0Judged}/{progress.p0Total}",
            f"- shards: {progress.shardsDone}/{progress.shardsTotal}, mined files: "
            f"{len(progress.minedFiles)}, calls: {progress.calls}{cost}",
            f"- last checkpoint: {progress.updatedAt}",
        ]
    if catalog:
        if (gap_line := _gap_line(catalog)) is not None:
            lines.append(gap_line)
        if catalog.injectionFlags:
            lines += [
                "",
                "## ⚠ Instruction-shaped content found in source",
                "",
                "A person should look at these:",
                "",
                *(f"- {one_line(flag, 300)}" for flag in catalog.injectionFlags),
            ]
        sme = [r for r in catalog.confirmed if r.confidence != "High"]
        defects = [r for r in catalog.confirmed if r.suspectedDefect]
        if sme or defects:
            lines += ["", "## Open questions from extraction", ""]
            for rule in sme:
                question = one_line(rule.smeQuestion or "confirm with an SME", 300)
                lines.append(
                    f"- **{rule.ruleId or one_line(rule.name, 80)}** ({rule.confidence}): {question}"
                )
            for rule in defects:
                label = rule.ruleId or one_line(rule.name, 80)
                lines.append(f"- **{label}** suspected defect: {one_line(rule.suspectedDefect, 300)}")

    if groupings:
        lines += [
            "",
            "## Groups (bootstrap first)",
            "",
            "| # | Group | Capability | Rules | Bootstrap |",
            "|---|---|---|---|---|",
        ]
        for index, group in enumerate(groupings.groups, start=1):
            lines.append(
                f"| {index} | {one_line(group.name, 60)} | `{group.capability}` | {len(group.ruleIds)} | "
                f"{'yes' if group.bootstrap else ''} |"
            )

    if state.propose.changes:
        lines += [
            "",
            "## Changes",
            "",
            "| Change | Capability | Rules | Gate | Repairs |",
            "|---|---|---|---|---|",
        ]
        for change in state.propose.changes:
            lines.append(
                f"| `{change.changeId}` | `{change.capability}` | {len(change.ruleIds)} | "
                f"{'✅ passed' if change.status == 'gate-passed' else '❌ ' + change.status} | "
                f"{change.gateAttempts} |"
            )
        failed = [c for c in state.propose.changes if c.status != "gate-passed"]
        if failed:
            lines += ["", "### Gate issues", ""]
            for change in failed:
                lines.append(f"**{change.changeId}**:")
                lines += [f"- {one_line(issue, 300)}" for issue in change.issues[:10]]
    if state.propose.outOfScope:
        lines += [
            "",
            "## Out of scope",
            "",
            "Every rule of these groups has a recorded `skip` disposition, so they get no change:",
            "",
            *(f"- `{one_line(slug, 80)}`" for slug in state.propose.outOfScope),
        ]

    if sites is not None:
        lines += ["", *_sites_section(sites)[:-1]]
    if acts is not None:
        lines += ["", *_evidence_section(acts)[:-1]]

    lines += [
        "",
        "## Budgets",
        "",
        f"- runner calls: {state.calls} (the run's total; journal replays are free)",
        "",
    ]
    if by_template:
        lines += [
            "### Calls by template",
            "",
            "| Template | Calls | Replayed | Repaired | Cost (USD) | Top schema errors |",
            "|---|---|---|---|---|---|",
        ]
        for template, stats in by_template.items():
            errors = ", ".join(one_line(str(e), 40) for e in stats.get("topErrors", [])) or "—"
            lines.append(
                f"| `{one_line(template, 40)}` | {stats.get('calls', 0)} | {stats.get('replayed', 0)} | "
                f"{stats.get('repaired', 0)} | ${float(stats.get('costUsd', 0.0)):.2f} | {errors} |"
            )
        lines.append("")

    lines += _findings_section(state)

    lines += ["## Resume / next steps", ""]
    lines += [
        f"- continue: `ds2 resume {state.outputDir}`",
        f"- inspect: `ds2 status {state.outputDir}`",
        f"- apply a change (planning boundary ends here): work in {state.outputDir}/openspec/ "
        "with the openspec apply flow",
        "",
    ]
    return "\n".join(lines)


def write_report(output_dir: Path, text: str) -> Path:
    path = output_dir / REPORT_FILENAME
    write_text_atomic(path, text)
    return path


__all__ = ["REPORT_FILENAME", "render_report", "write_report"]
