"""``ds2 tracker watch`` — rebuild the views whenever a run changes. Zero runner calls.

Polling, not filesystem events: every ``interval`` seconds the signal files of
every discovered run (catalog, groupings, state, journal, disposition and parity
stores, the handoff record, and — for a handed-off run — every file of the linked
target's port changes) and the set of run directories are compared by
modification time and size; any change triggers a rebuild. A view is rewritten only when its content
differs beyond the banner stamp, one delta line is printed per rebuild, and a
torn read keeps the previous views and retries at the next poll. The loop ends
on interrupt, after a single pass with ``once``, or — with ``until_done`` — after
the rebuild in which every included run's propose stage is done.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from derive_spec_v2.extract.pipeline import ANALYSIS_SUBDIR, RULES_RESULT_FILENAME
from derive_spec_v2.findings import Finding
from derive_spec_v2.group import GROUPINGS_FILENAME
from derive_spec_v2.models.disposition import DISPOSITIONS_FILENAME
from derive_spec_v2.models.handoff import HANDOFF_FILENAME, HandoffRecord
from derive_spec_v2.models.parity import PARITY_FILENAME
from derive_spec_v2.reconcile import CLASSES, discover_port_changes
from derive_spec_v2.state import JOURNAL_FILENAME, STATE_DIRNAME, STATE_FILENAME
from derive_spec_v2.tracker import (
    DEFAULT_STALL_MINUTES,
    RUNGS,
    UNASSIGNED,
    TrackerConfig,
    TrackerResult,
    build_rollup,
    discover_runs,
    health_findings,
)
from derive_spec_v2.tracker.views import write_views

Signature = dict[str, tuple[float, int]]

SIGNAL_FILES: tuple[tuple[str, str], ...] = (
    (ANALYSIS_SUBDIR, RULES_RESULT_FILENAME),
    (ANALYSIS_SUBDIR, GROUPINGS_FILENAME),
    (STATE_DIRNAME, STATE_FILENAME),
    (STATE_DIRNAME, JOURNAL_FILENAME),
    (STATE_DIRNAME, DISPOSITIONS_FILENAME),
    (STATE_DIRNAME, PARITY_FILENAME),
    (STATE_DIRNAME, HANDOFF_FILENAME),
)


def _target_signals(directory: Path, signature: Signature) -> None:
    """mtime + size of every file of the linked target's port changes (active
    and archived), so an in-place fix in the target triggers a rebuild."""
    record_file = directory / STATE_DIRNAME / HANDOFF_FILENAME
    try:
        record = HandoffRecord.model_validate_json(record_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    target = Path(record.target)
    for port in discover_port_changes(target):
        for path in sorted(port.directory.rglob("*")):
            try:
                stat = path.stat()
            except OSError:
                continue
            if path.is_file():
                rel = path.relative_to(port.directory.parent).as_posix()
                signature[f"{directory.name}/target/{port.location}/{rel}"] = (stat.st_mtime, stat.st_size)


def signal_signature(parent: Path) -> Signature:
    """mtime + size of every signal file of every run directory under ``parent``
    (and the run set itself, so a new run directory is a change)."""
    signature: Signature = {}
    if not parent.is_dir():
        return signature
    for directory in sorted(parent.iterdir()):
        if not (directory / STATE_DIRNAME / STATE_FILENAME).is_file():
            continue
        signature[directory.name] = (0.0, 0)
        for sub, name in SIGNAL_FILES:
            path = directory / sub / name
            try:
                stat = path.stat()
            except OSError:
                continue
            signature[f"{directory.name}/{sub}/{name}"] = (stat.st_mtime, stat.st_size)
        _target_signals(directory, signature)
    return signature


def _stages(run) -> str:  # noqa: ANN001 - TrackerRun
    return "/".join(run.stages.get(stage, "?") for stage in ("extract", "group", "propose"))


def delta_line(before: TrackerResult | None, after: TrackerResult) -> str:
    """What changed between two builds: files per rung and rules per feature,
    and each included run's phase and stage statuses."""
    parts: list[str] = []
    previous_rollups = {r.feature: r for r in before.rollups} if before else {}
    for rollup in after.rollups:
        previous = previous_rollups.get(rollup.feature)
        changes: list[str] = []
        for rung in RUNGS[1:]:
            now_count = rollup.files_per_rung.get(rung, 0)
            then_count = previous.files_per_rung.get(rung, 0) if previous else 0
            if now_count != then_count:
                changes.append(f"{now_count - then_count:+d} {rung}")
        then_rules = previous.rules if previous else 0
        if rollup.rules != then_rules:
            changes.append(f"{rollup.rules - then_rules:+d} rules")
        if changes:
            name = "unassigned" if rollup.feature == UNASSIGNED else rollup.feature
            parts.append(f"{name}: " + ", ".join(changes))
    previous_runs = {r.directory.name: r for r in before.runs} if before else {}
    for run in after.runs:
        if not run.included:
            continue
        previous = previous_runs.get(run.directory.name)
        if previous is None or run.phase != previous.phase or _stages(run) != _stages(previous):
            parts.append(f"{run.directory.name}: {run.phase} [{_stages(run)}]")
        if run.reconciliation is not None:
            then = (previous.reconciliation if previous else None) or {}
            moved = [
                f"{run.reconciliation.get(name, 0) - then.get(name, 0):+d} {name}"
                for name in (*CLASSES, "archived")
                if run.reconciliation.get(name, 0) != then.get(name, 0)
            ]
            if moved:
                parts.append(f"{run.directory.name}: " + ", ".join(moved))
    return "; ".join(parts) or "no count changes"


def _torn(result: TrackerResult) -> list[Finding]:
    """Run files that failed to parse this pass (a write in progress, most
    likely) — never the stable 'unreadable state' skip of a corrupt run."""
    return [
        f
        for f in result.health
        if f.code == "W_TRACKER_RUN_SKIPPED"
        and "unreadable" in f.message
        and "unreadable state" not in f.message
    ]


@dataclass
class WatchOutcome:
    passes: int = 0
    rebuilds: int = 0
    lines: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    stopped: str = ""  # once | done | interrupt | passes


def watch(
    home: Path,
    config: TrackerConfig,
    *,
    interval: float = 5.0,
    stall_minutes: float = DEFAULT_STALL_MINUTES,
    once: bool = False,
    until_done: bool = False,
    emit: Callable[[str], None] = print,
    sleep: Callable[[float], None] = time.sleep,
    max_passes: int | None = None,
    clock: Callable[[], str] = lambda: time.strftime("%H:%M:%S"),
) -> WatchOutcome:
    """The loop. ``sleep``/``clock``/``max_passes`` are seams for tests."""
    outcome = WatchOutcome()
    parent = home.parent
    previous: TrackerResult | None = None
    last_signature: Signature | None = None
    try:
        while True:
            outcome.passes += 1
            signature = signal_signature(parent)
            if signature != last_signature:
                result = build_rollup(config, discover_runs(parent), stall_minutes=stall_minutes)
                result.health = health_findings(result)
                torn = _torn(result)
                if torn:
                    # keep the previous views; the next poll re-reads the file
                    for finding in torn:
                        line = f"{clock()} {finding.render()} — views kept, retrying"
                        emit(line)
                        outcome.lines.append(line)
                    outcome.findings.extend(torn)
                else:
                    written = write_views(home, result, only_if_changed=True)
                    line = (
                        f"{clock()} rebuilt ({len(written)} view(s) changed): {delta_line(previous, result)}"
                    )
                    emit(line)
                    outcome.lines.append(line)
                    outcome.rebuilds += 1
                    previous = result
                    last_signature = signature
            if once:
                outcome.stopped = "once"
                break
            if (
                until_done
                and previous is not None
                and any(r.included for r in previous.runs)
                and all(r.done for r in previous.runs if r.included)
            ):
                outcome.stopped = "done"
                break
            if max_passes is not None and outcome.passes >= max_passes:
                outcome.stopped = "passes"
                break
            sleep(interval)
    except KeyboardInterrupt:
        outcome.stopped = "interrupt"  # not a finding: the views on disk are simply current
    return outcome
