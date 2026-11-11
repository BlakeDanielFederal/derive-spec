"""``ds2 tracker watch`` — rebuild the views whenever a run changes. Zero runner calls.

Polling, not filesystem events: every ``interval`` seconds the signal files of
every discovered run (catalog, groupings, state, journal, disposition, carry, and
parity stores, the handoff record, and — for a handed-off run — every file of the
linked target's port changes) and the set of run directories are compared by
modification time and size; any change triggers a rebuild. So does an unfinished
run's newest write crossing a multiple of the stall threshold (``floor(age /
stall)`` is part of the signature), so a run turning stalled reaches the views
with no file changed. A view is rewritten only when its content
differs beyond the banner stamp, one delta line is printed per rebuild, and a
torn read keeps the previous views and retries at the next poll — only while the
failing file keeps changing, for at most ``TORN_PASSES`` passes; a file that stays
unreadable is reported skipped and the views rebuild without it. The loop ends
on interrupt, after a single pass with ``once``, or — with ``until_done`` — after
the rebuild in which every included run is finished (propose done, or a stage
failed).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from derive_spec_v2.extract.pipeline import ANALYSIS_SUBDIR, RULES_RESULT_FILENAME
from derive_spec_v2.findings import Finding
from derive_spec_v2.group import GROUPINGS_FILENAME
from derive_spec_v2.models.carry import CARRY_FILENAME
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
    newest_write,
)
from derive_spec_v2.tracker.views import write_views

Signature = dict[str, tuple[float, int]]
# failing run file → its (mtime, size) when last seen failing, and consecutive failing passes
Tears = dict[Path, tuple[tuple[float, int] | None, int]]
TORN_PASSES = 3  # a read failure is retried at most this many passes while its file keeps changing

SIGNAL_FILES: tuple[tuple[str, str], ...] = (
    (ANALYSIS_SUBDIR, RULES_RESULT_FILENAME),
    (ANALYSIS_SUBDIR, GROUPINGS_FILENAME),
    (STATE_DIRNAME, STATE_FILENAME),
    (STATE_DIRNAME, JOURNAL_FILENAME),
    (STATE_DIRNAME, DISPOSITIONS_FILENAME),
    (STATE_DIRNAME, CARRY_FILENAME),
    (STATE_DIRNAME, PARITY_FILENAME),
    (STATE_DIRNAME, HANDOFF_FILENAME),
    # add-drafted-acts-and-extraction-guards (D21): acts, evidence, sites and their dispositions
    (ANALYSIS_SUBDIR, "acts.json"),
    (STATE_DIRNAME, "evidence.json"),
    (ANALYSIS_SUBDIR, "sites.json"),
    (STATE_DIRNAME, "site-dispositions.json"),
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


def signal_signature(
    parent: Path, *, stall_minutes: float | None = None, now: float | None = None
) -> Signature:
    """mtime + size of every signal file of every run directory under ``parent``
    (and the run set itself, so a new run directory is a change). With
    ``stall_minutes`` and ``now``, each unfinished run also contributes
    ``floor(age / stall)`` of its newest checkpoint or state write: crossing the
    stall threshold is a change, though no file changed (D17)."""
    signature: Signature = {}
    if not parent.is_dir():
        return signature
    for run in discover_runs(parent):
        directory = run.directory
        signature[directory.name] = (0.0, 0)
        for sub, name in SIGNAL_FILES:
            path = directory / sub / name
            try:
                stat = path.stat()
            except OSError:
                continue
            signature[f"{directory.name}/{sub}/{name}"] = (stat.st_mtime, stat.st_size)
        _target_signals(directory, signature)
        if stall_minutes and stall_minutes > 0 and now is not None and run.stages and not run.finished:
            written = newest_write(directory)
            if written:
                signature[f"{directory.name}/stall"] = (float((now - written) // (stall_minutes * 60)), 0)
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
        then_open = previous.sitesOpen if previous else 0
        if rollup.sitesOpen != then_open:
            changes.append(f"{rollup.sitesOpen - then_open:+d} open sites")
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
        if run.evidence is not None and run.evidence != (previous.evidence if previous else None):
            parts.append(
                f"{run.directory.name}: {run.evidence['witnessed']}/{run.evidence['acted']} witnessed"
            )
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


def _file_stat(path: Path) -> tuple[float, int] | None:
    try:
        stat = path.stat()
    except OSError:
        return None
    return (stat.st_mtime, stat.st_size)


def _torn(result: TrackerResult, tears: Tears) -> tuple[list[Finding], Tears]:
    """The skips of this build that may be a write in progress, and the failing
    files to remember for the next pass. A skip flagged ``torn`` stays torn only
    while its file's (mtime, size) keeps changing between passes (a first failure
    counts as a change), for at most ``TORN_PASSES`` passes; after that it is
    lasting and the views rebuild with that run reported skipped (D17). Reads the
    structured ``RunSkip`` flags only, never a message."""
    torn: list[Finding] = []
    seen: Tears = {}
    for run in result.runs:
        for skip in run.skips:
            if not skip.torn or skip.path is None:
                continue
            stat = _file_stat(skip.path)
            before = tears.get(skip.path)
            passes = before[1] + 1 if before else 1
            seen[skip.path] = (stat, passes)
            if (before is None or before[0] != stat) and passes <= TORN_PASSES:
                torn.append(skip.finding)
    return torn, seen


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
    now: Callable[[], float] = time.time,
) -> WatchOutcome:
    """The loop. ``sleep``/``clock``/``now``/``max_passes`` are seams for tests
    (``now`` is the epoch the stall signal and the stall lint measure against)."""
    outcome = WatchOutcome()
    parent = home.parent
    previous: TrackerResult | None = None
    last_signature: Signature | None = None
    tears: Tears = {}
    try:
        while True:
            outcome.passes += 1
            moment = now()
            signature = signal_signature(parent, stall_minutes=stall_minutes, now=moment)
            if signature != last_signature:
                result = build_rollup(config, discover_runs(parent), stall_minutes=stall_minutes, now=moment)
                result.health = health_findings(result)
                torn, tears = _torn(result, tears)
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
                and all(r.finished for r in previous.runs if r.included)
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
