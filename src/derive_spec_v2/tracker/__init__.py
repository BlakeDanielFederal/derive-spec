"""The extraction tracker — estate-scoped coverage, derived across runs.

Zero runner calls: the tracker is fully deterministic. It reads each discovered
run's shard list, its catalog (a mid-run checkpoint or the final one), groups,
change gates, disposition and parity stores, and the newest journaled call;
joins them onto the inventory produced by the vendored source walk; and renders
bannered views. ``tracker.toml`` is the only hand-edited file in the tracker home.
"""

from __future__ import annotations

import json
import os
import time
import tomllib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from derive_spec_v2.extract.pipeline import ANALYSIS_SUBDIR, MODULES_FILENAME, RULES_RESULT_FILENAME
from derive_spec_v2.extract.shards import SKIP_DIRS, SOURCE_EXT, count_lines, matcher
from derive_spec_v2.findings import Finding, error, warning
from derive_spec_v2.group import GROUPINGS_FILENAME
from derive_spec_v2.models.carry import carried_rule_ids
from derive_spec_v2.models.disposition import UnreadableStoreError, latest_answers, load_store
from derive_spec_v2.models.grouping import GroupingsFile
from derive_spec_v2.models.handoff import is_handed_off
from derive_spec_v2.models.parity import latest_verdicts, load_parity
from derive_spec_v2.models.rules import RuleCatalog, folded_still_confirmed
from derive_spec_v2.models.state import RunStateDoc
from derive_spec_v2.packet import needs_call
from derive_spec_v2.reconcile import (
    KeyResult,
    Reconciliation,
    catalog_scenario,
    cited_paths,
    reconcile,
    resolve_pair,
    verdict_is_current,
)
from derive_spec_v2.state import JOURNAL_FILENAME, STATE_DIRNAME, STATE_FILENAME

TOML_FILENAME = "tracker.toml"
DEFAULT_HOME = Path("derived-specs") / "tracker"

# discovered (the walk found it) → mined (an extractor covered it) → sighted (a
# candidate awaiting its referee cites it) → confirmed → grouped → proposed
# (in a gate-passed change) → verified (every confirming rule has a passing
# parity verdict). A rung is the surviving state: a refuted sighting drops back.
RUNGS = ("discovered", "mined", "sighted", "confirmed", "grouped", "proposed", "verified")
PASSING_VERDICTS = frozenset({"same", "meets", "expected_diff"})
DEFAULT_STALL_MINUTES = 15.0
UNASSIGNED = "(unassigned)"

_KIND_BY_EXT = {
    ".cbl": "cobol",
    ".cob": "cobol",
    ".cobol": "cobol",
    ".cpy": "cobol",
    ".rpg": "rpg",
    ".rpgle": "rpg",
    ".sqlrpgle": "rpg",
    ".jcl": "jcl",
    ".sql": "sql",
    ".pks": "sql",
    ".pkb": "sql",
    ".plsql": "sql",
    ".java": "java",
    ".kt": "kotlin",
    ".cs": "dotnet",
    ".vb": "dotnet",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".py": "python",
    ".rb": "ruby",
    ".php": "php",
    ".go": "go",
    ".rs": "rust",
    ".swift": "swift",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".sh": "shell",
}


def kind_for(path: str) -> str:
    return _KIND_BY_EXT.get(Path(path).suffix.lower(), "other")


# ---------------------------------------------------------------------------
# tracker.toml — the only hand-edited input


@dataclass
class Feature:
    name: str
    area: str = ""
    selection: list[str] = field(default_factory=list)


@dataclass
class Exclusion:
    glob: str
    reason: str = ""


@dataclass
class Signoff:
    feature: str
    when: str = ""


@dataclass
class Retired:
    run: str  # a run directory name beside the tracker home
    reason: str = ""


@dataclass
class TrackerConfig:
    source_root: Path
    features: list[Feature] = field(default_factory=list)
    exclusions: list[Exclusion] = field(default_factory=list)
    signoffs: list[Signoff] = field(default_factory=list)
    retired: list[Retired] = field(default_factory=list)


def read_tracker_toml(path: Path) -> tuple[TrackerConfig | None, list[Finding]]:
    """Parse tracker.toml; setup errors come back as E_CONFIG findings."""
    if not path.is_file():
        return None, [
            error("E_CONFIG", f"no tracker.toml at {path} (run: ds2 tracker init <source>)", where=str(path))
        ]
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        return None, [error("E_CONFIG", f"tracker.toml does not parse: {exc}", where=str(path))]

    findings: list[Finding] = []
    source = data.get("source", {})
    if not isinstance(source, dict):
        return None, [
            error("E_CONFIG", 'tracker.toml\'s source must be a table: [source] root = "…"', where=str(path))
        ]
    root = source.get("root")
    if not root:
        return None, [error("E_CONFIG", "tracker.toml needs [source] root", where=str(path))]
    features: list[Feature] = []
    for index, raw in enumerate(data.get("features", []), start=1):
        if not isinstance(raw, dict):
            findings.append(error("E_CONFIG", f"feature #{index} is not a table", where=str(path)))
            continue
        name = str(raw.get("name") or "").strip()
        raw_selection = raw.get("selection", [])
        if not isinstance(raw_selection, list) or not all(isinstance(s, str) for s in raw_selection):
            # a string would be read per character, and "*" matches the whole estate
            findings.append(
                error(
                    "E_CONFIG",
                    f"feature '{name or index}': selection must be a list of strings "
                    '(selection = ["dir/*"])',
                    where=str(path),
                )
            )
            continue
        selection = [s.strip() for s in raw_selection if s.strip()]
        if not name:
            findings.append(error("E_CONFIG", f"feature #{index} has no name", where=str(path)))
        if not selection:
            findings.append(error("E_CONFIG", f"feature '{name or index}' has no selection", where=str(path)))
        if name and selection:
            features.append(Feature(name=name, area=str(raw.get("area", "")), selection=selection))
    exclusions = [
        Exclusion(glob=str(e.get("glob", "")), reason=str(e.get("reason", "")))
        for e in data.get("exclusions", [])
        if isinstance(e, dict) and str(e.get("glob", "")).strip()
    ]
    signoffs = [
        Signoff(feature=str(s.get("feature", "")), when=str(s.get("when", "")))
        for s in data.get("signoffs", [])
        if isinstance(s, dict) and str(s.get("feature", "")).strip()
    ]
    retired = [
        Retired(run=str(r.get("run", "")).strip(), reason=str(r.get("reason", "")))
        for r in data.get("retired", [])
        if isinstance(r, dict) and str(r.get("run", "")).strip()
    ]
    if findings:
        return None, findings
    return (
        TrackerConfig(
            source_root=Path(str(root)).expanduser(),
            features=features,
            exclusions=exclusions,
            signoffs=signoffs,
            retired=retired,
        ),
        [],
    )


# ---------------------------------------------------------------------------
# runs, items, rollup


@dataclass(frozen=True)
class RunSkip:
    """One ``W_TRACKER_RUN_SKIPPED`` a build reported for a run, kept structured so
    the watch never reads a message (D17). ``path`` is the run file that failed to
    read; ``torn`` says the failure may be a write in progress (a file written in
    place that did not parse), and the watch then decides by that file's (mtime,
    size) whether it is. A lasting skip — a mismatched system, unreadable state, an
    unreadable dispositions store, an unjoined target — is never torn."""

    finding: Finding
    path: Path | None = None
    torn: bool = False


@dataclass
class TrackerRun:
    directory: Path
    system: str
    run_id: str
    created: str
    included: bool = True
    reason: str = ""
    retired: bool = False  # taken off the ladder by hand (tracker.toml [[retired]])
    stages: dict[str, str] = field(default_factory=dict)  # extract/group/propose → status
    partial: bool = False  # the catalog on disk is a mid-run checkpoint
    progress: dict[str, Any] | None = None  # the checkpoint's progress block (minedFiles as a count)
    last_call: dict[str, Any] | None = None  # newest journaled call: label, at, done, ok
    last_write: str = ""  # newest checkpoint or state write, ISO UTC
    last_write_epoch: float = 0.0
    stalled_minutes: int | None = None  # set when stages are not done and the last write is old
    # handed-off runs: keys per classification in the linked target, plus "archived"
    reconciliation: dict[str, int] | None = None
    # runs with an acts or evidence store: rules with an act, and those whose current
    # legacy evidence holds (add-drafted-acts-and-extraction-guards D21)
    evidence: dict[str, int] | None = None
    skips: list[RunSkip] = field(default_factory=list)  # this build's W_TRACKER_RUN_SKIPPED

    @property
    def done(self) -> bool:
        return self.stages.get("propose") == "done"

    @property
    def failed(self) -> bool:
        """A stage recorded ``failed`` — terminal (D17)."""
        return "failed" in self.stages.values()

    @property
    def finished(self) -> bool:
        """Nothing more will happen without the operator: propose is done, or a stage
        failed. A finished run is never a stall and ends ``watch --until-done``."""
        return self.done or self.failed

    @property
    def phase(self) -> str:
        """Where extraction is: the checkpoint's phase, else inferred from the stage."""
        if self.progress:
            return str(self.progress.get("phase", "?"))
        return "done" if self.stages.get("extract") == "done" else "no catalog yet"


@dataclass
class TrackerItem:
    path: str
    kind: str
    loc: int
    features: list[str] = field(default_factory=list)
    excluded: bool = False
    exclusion_reason: str = ""
    rung: str = "discovered"
    mined_by: list[str] = field(default_factory=list)  # run directory names
    rules: dict[str, list[str]] = field(default_factory=dict)  # sighted/confirmed/…/verified → rule ids
    flaggedRuleIds: list[str] = field(default_factory=list)  # rules needing a product call
    dispositions: dict[str, str] = field(default_factory=dict)  # ruleId → recorded disposition
    parityVerdicts: dict[str, str] = field(default_factory=dict)  # ruleId → current parity verdict
    keyTiers: dict[str, str] = field(default_factory=dict)  # covering key → verified/resolved/asserted
    refutedKeys: list[str] = field(default_factory=list)  # keys refuted in the linked target
    # run-qualified rule id → its act kind and CURRENT legacy / coverage / mutation results (D21)
    legacyEvidence: dict[str, dict[str, str]] = field(default_factory=dict)
    # this file's decision sites with their class, from the newest included run with an inventory
    sites: list[dict[str, Any]] = field(default_factory=list)
    changed_at: str = ""  # newest touching run's ISO date, for sign-off staleness


@dataclass
class Rollup:
    feature: str
    files_per_rung: dict[str, int] = field(default_factory=dict)
    rules: int = 0
    callsNeeded: int = 0  # flagged rules citing member items
    decided: int = 0  # flagged rules with a recorded disposition
    parityDecided: int = 0  # rules with a recorded parity verdict
    acted: int = 0  # rules with an act (drafted or hand)
    witnessed: int = 0  # of those, rules whose current legacy evidence holds
    sitesTotal: int = 0  # decision sites in member files
    sitesOpen: int = 0  # of those, neither cited nor marked not-a-rule
    inventoried: bool = False  # an included run has a site inventory


@dataclass
class TrackerResult:
    config: TrackerConfig
    items: list[TrackerItem]
    runs: list[TrackerRun]
    rollups: list[Rollup]
    health: list[Finding]
    anomalies: list[str]


def discover_runs(parent: Path) -> list[TrackerRun]:
    """Every directory under `parent` holding a run state file."""
    runs: list[TrackerRun] = []
    if not parent.is_dir():
        return runs
    for directory in sorted(parent.iterdir()):
        state_path = directory / STATE_DIRNAME / STATE_FILENAME
        if not state_path.is_file():
            continue
        try:
            state = RunStateDoc.model_validate_json(state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            runs.append(
                TrackerRun(
                    directory=directory,
                    system="?",
                    run_id="?",
                    created="",
                    included=False,
                    reason="unreadable state",
                )
            )
            continue
        runs.append(
            TrackerRun(
                directory=directory,
                system=state.system,
                run_id=state.runId,
                created=state.created,
                stages={
                    "extract": state.extract.status.value,
                    "group": state.group.status.value,
                    "propose": state.propose.status.value,
                },
            )
        )
    return runs


def build_inventory(
    source_root: Path, features: list[Feature], exclusions: list[Exclusion]
) -> list[TrackerItem]:
    """The denominator: the vendored source walk, one item per minable file."""
    items: list[TrackerItem] = []
    for root, dirs, names in os.walk(source_root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        for name in sorted(names):
            if Path(name).suffix.lower() not in SOURCE_EXT:
                continue
            path = Path(root) / name
            rel = path.relative_to(source_root).as_posix()
            item = TrackerItem(path=rel, kind=kind_for(rel), loc=count_lines(str(path)) or 0)
            for feature in features:
                if any(matcher(sel)(rel) for sel in feature.selection):
                    item.features.append(feature.name)
            for exclusion in exclusions:
                if matcher(exclusion.glob)(rel):
                    item.excluded = True
                    item.exclusion_reason = exclusion.reason
                    break
            items.append(item)
    return sorted(items, key=lambda i: i.path)


def _skip(
    run: TrackerRun, health: list[Finding], message: str, *, path: Path | None = None, torn: bool = False
) -> None:
    """Report ``W_TRACKER_RUN_SKIPPED`` for ``run`` and record it on the run (``RunSkip``)."""
    finding = warning("W_TRACKER_RUN_SKIPPED", f"{run.directory.name}: {message}")
    health.append(finding)
    run.skips.append(RunSkip(finding=finding, path=path, torn=torn))


def _read_json(path: Path, health: list[Finding], run: TrackerRun) -> Any | None:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        _skip(run, health, f"unreadable {path.name}", path=path, torn=True)
        return None


def _rung_rank(rung: str) -> int:
    return RUNGS.index(rung) if rung in RUNGS else -1


def _newest_call(run_dir: Path) -> dict[str, Any] | None:
    """The newest journaled call and whether its result landed — the liveness
    signal a reader wants beside the checkpoint (a torn last line is skipped; lines
    decode with replacement, so a half-written multi-byte character cannot crash)."""
    path = run_dir / STATE_DIRNAME / JOURNAL_FILENAME
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    last: dict[str, Any] | None = None
    results: dict[str, bool] = {}
    for line in raw.splitlines():
        try:
            record = json.loads(line.decode("utf-8", errors="replace"))
        except ValueError:
            continue
        if record.get("type") == "call":
            last = record
        elif record.get("type") == "result":
            results[str(record.get("key", ""))] = bool(record.get("ok"))
    if last is None:
        return None
    key = str(last.get("key", ""))
    return {
        "label": str(last.get("label", "")),
        "at": str(last.get("at", "")),
        "done": key in results,
        "ok": results.get(key),
    }


def newest_write(run_dir: Path) -> float:
    """Epoch of the newest checkpoint or state write, 0.0 when neither exists."""
    stamps: list[float] = []
    for path in (
        run_dir / ANALYSIS_SUBDIR / RULES_RESULT_FILENAME,
        run_dir / STATE_DIRNAME / STATE_FILENAME,
    ):
        try:
            stamps.append(path.stat().st_mtime)
        except OSError:
            continue
    return max(stamps, default=0.0)


def _touch(item: TrackerItem, run: TrackerRun, rung: str, rule_id: str = "") -> None:
    if rung == "mined":
        if run.directory.name not in item.mined_by:
            item.mined_by.append(run.directory.name)
    else:
        bucket = item.rules.setdefault(rung, [])
        if rule_id and rule_id not in bucket:
            bucket.append(rule_id)
    if run.created[:10] > (item.changed_at or ""):
        item.changed_at = run.created[:10]


def _reconciliation(run: TrackerRun, health: list[Finding]) -> Reconciliation | None:
    """The linked target's reconciliation for a handed-off run (None otherwise)."""
    if not is_handed_off(run.directory):
        return None
    pair, findings = resolve_pair(run.directory)
    if pair is None:
        code = findings[0].code if findings else "?"
        _skip(run, health, f"its handoff target was not joined ({code}); counted from the run alone")
        return None
    try:
        return reconcile(pair)
    except UnreadableStoreError as exc:  # the store is reported where join_run reads it
        _skip(
            run,
            health,
            f"its handoff target was not joined ({exc.finding.code}); counted from the run alone",
        )
        return None


def join_run(items: list[TrackerItem], run: TrackerRun, health: list[Finding], anomalies: list[str]) -> None:
    """The mechanical joins for one run; unknown references become anomalies.

    A handed-off run climbs on the reconciled keys of its target, judged across the
    target (``Reconciliation.judged``, shared with carry): refuted keys stop covering
    their files, keys added by hand cover the files their resolved citations name, a
    moved key is neither, and only verdicts that witnessed today's scenario count.
    """
    by_path = {item.path: item for item in items}

    def q(key: str) -> str:
        """A rule id as items record it: qualified by its run, so two sibling runs'
        RULE-001 — different rules — never merge."""
        return f"{run.directory.name}:{key}"

    rec = _reconciliation(run, health)
    parity_keys: dict[str, tuple[str, KeyResult]] = {}  # key → (change id, result)
    refuted: set[str] = set()
    hand_added: set[str] = set()
    if rec is not None:
        for port, key, result, judgment in rec.judged():
            if judgment == "refuted":
                refuted.add(key)
            elif judgment == "added":
                hand_added.add(key)
            if result.in_parity:
                parity_keys[key] = (port.change_id, result)
        run.reconciliation = rec.counts() | {"archived": rec.archived()}

    def resolve(path: str, rung: str, rule_id: str = "") -> None:
        item = by_path.get(path)
        if item is None:
            anomalies.append(
                f"{run.directory.name}: {rung} references '{path}', "
                "which the inventory walk does not discover"
            )
            return
        _touch(item, run, rung, q(rule_id) if rule_id else "")

    analysis = run.directory / ANALYSIS_SUBDIR
    for shard in _read_json(analysis / MODULES_FILENAME, health, run) or []:
        if isinstance(shard, dict):
            for rel in shard.get("files", []):
                resolve(str(rel), "mined")

    confirmed: dict[str, str] = {}  # ruleId → citation path
    catalog: RuleCatalog | None = None
    rules_result = _read_json(analysis / RULES_RESULT_FILENAME, health, run)
    if rules_result is not None:
        try:
            catalog = RuleCatalog.model_validate(rules_result)
        except ValueError as exc:
            _skip(run, health, f"unreadable rules ({exc})", path=analysis / RULES_RESULT_FILENAME, torn=True)
            catalog = None
        else:
            run.partial = catalog.partial
            if duplicates := folded_still_confirmed(catalog):
                # flagged, never rewritten: renumbering would break every id-keyed record (D2)
                health.append(
                    warning(
                        "W_CATALOG_FOLDED_CONFIRMED",
                        f"{run.directory.name}: {len(duplicates)} rule(s) are both folded into another "
                        "rule and still confirmed (extracted before merged duplicates were removed): "
                        f"{', '.join(duplicates)}; re-derive for a clean catalog",
                    )
                )
            if catalog.progress is not None:
                # the checkpoint's mined list: lens-mode runs have no shard list file
                for rel in catalog.progress.minedFiles:
                    resolve(rel, "mined")
                run.progress = catalog.progress.model_dump(mode="json", exclude={"minedFiles"}) | {
                    "minedFiles": len(catalog.progress.minedFiles)
                }
            for rule in catalog.pending:
                resolve(rule.source.split(":")[0], "sighted")
            for rule in catalog.confirmed:
                citation = rule.source.split(":")[0]
                if catalog.partial:
                    resolve(citation, "confirmed")  # no id: ids exist only at completion
                    continue
                rule_id = rule.ruleId or ""
                if rule_id in refuted:
                    item = by_path.get(citation)
                    if item is not None and q(rule_id) not in item.refutedKeys:
                        item.refutedKeys.append(q(rule_id))
                    continue  # the operator refuted it: the file drops back to mined
                confirmed[rule_id] = citation
                resolve(citation, "confirmed", rule_id)
    run.last_call = _newest_call(run.directory)
    run.last_write_epoch = newest_write(run.directory)
    if run.last_write_epoch:
        run.last_write = datetime.fromtimestamp(run.last_write_epoch, UTC).isoformat(timespec="seconds")

    grouped_ids: set[str] = set()
    groupings = _read_json(analysis / GROUPINGS_FILENAME, health, run)
    if groupings is not None:
        try:
            parsed = GroupingsFile.model_validate(groupings)
        except ValueError:
            parsed = GroupingsFile()
        for group in parsed.groups:
            grouped_ids.update(group.ruleIds)

    proposed_ids: set[str] = set()
    try:
        state = RunStateDoc.model_validate_json(
            (run.directory / STATE_DIRNAME / STATE_FILENAME).read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        state = None
    current_hashes: dict[tuple[str, str], str] = {}  # (change, rule) → today's scenario hash
    if rec is not None:
        proposed_ids = {key for key in parity_keys if key in confirmed}
    elif state is not None:
        by_id = {rule.ruleId: rule for rule in catalog.confirmed} if catalog is not None else {}
        for change in state.propose.changes:
            if change.status == "gate-passed":
                proposed_ids.update(change.ruleIds)
                for rule_id in change.ruleIds:
                    if rule_id in by_id:
                        current_hashes[(change.changeId, rule_id)] = catalog_scenario(by_id[rule_id])["hash"]

    try:
        answers = latest_answers(load_store(run.directory))
    except UnreadableStoreError as exc:  # joined as no answers, and said so (D15): lasting
        answers = {}
        _skip(
            run,
            health,
            f"{exc.path.name} is not a readable dispositions store ({exc.reason}); "
            "none of its answers are joined",
        )
    carried = carried_rule_ids(run.directory)  # read once: rules carrying a prior run's answers
    flagged_rules = (
        [rule for rule in catalog.confirmed if needs_call(rule, catalog.coverage, carried)]
        if catalog is not None and not catalog.partial
        else []
    )
    for rule in flagged_rules:
        rid = rule.ruleId or ""
        citation = confirmed.get(rid)
        if citation is None:
            continue
        item = by_path.get(citation)
        if item is not None and q(rid) not in item.flaggedRuleIds:
            item.flaggedRuleIds.append(q(rid))
    # only verdicts that witnessed today's scenario count
    verdicts: dict[str, str] = {}
    try:
        recorded = latest_verdicts(load_parity(run.directory))
    except UnreadableStoreError as exc:  # joined as no verdicts, and said so (D15): lasting
        recorded = {}
        _skip(
            run,
            health,
            f"{exc.path.name} is not a readable parity store ({exc.reason}); none of its verdicts are joined",
        )
    for (change_id, rule_id), record in recorded.items():
        if rec is not None:
            joined = parity_keys.get(rule_id)
            if joined is None or joined[0] != change_id or joined[1].scenario is None:
                continue
            result = joined[1]
            current = verdict_is_current(
                record.scenarioHash,
                result.scenario["hash"],
                handed_off=True,
                classification=result.classification,
            )
        else:
            today = current_hashes.get((change_id, rule_id))
            current = today is None or verdict_is_current(
                record.scenarioHash, today, handed_off=False, classification=None
            )
        if current:
            verdicts[rule_id] = record.verdict
    for rule_id, citation in confirmed.items():
        answer = answers.get(rule_id)
        if answer is not None:
            item = by_path.get(citation)
            if item is not None:
                item.dispositions[q(rule_id)] = answer.disposition
        if rule_id in verdicts:
            item = by_path.get(citation)
            if item is not None:
                item.parityVerdicts[q(rule_id)] = verdicts[rule_id]
        if rule_id in grouped_ids:
            resolve(citation, "grouped", rule_id)
        if rule_id in proposed_ids:
            resolve(citation, "proposed", rule_id)
            item = by_path.get(citation)
            joined = parity_keys.get(rule_id)
            if item is not None and joined is not None and joined[1].tier:
                item.keyTiers[q(rule_id)] = joined[1].tier

    # keys added by hand (in place, or in a hand-written port change) cover what their
    # resolved citations name; a derived key, moved or not, is covered by its catalog citation
    legacy_root = Path(rec.pair.state.source).expanduser() if rec is not None else None
    for key, (_change_id, result) in sorted(parity_keys.items()):
        if key not in hand_added or result.tier != "resolved" or result.entry is None:
            continue
        for rel in cited_paths(result.entry.citation, legacy_root):
            resolve(rel, "proposed", key)
            item = by_path.get(rel)
            if item is not None:
                item.keyTiers[q(key)] = result.tier
                if key in verdicts:
                    item.parityVerdicts[q(key)] = verdicts[key]

    _join_evidence(run, by_path, confirmed, health)


def _join_evidence(
    run: TrackerRun, by_path: dict[str, TrackerItem], confirmed: dict[str, str], health: list[Finding]
) -> None:
    """Attach each rule's act kind and CURRENT legacy / coverage / mutation results to the
    file its citation names, by the currency rule `ds2 acts status` uses (stale evidence
    is not joined). A run with neither an acts store nor an evidence store joins nothing.
    An unreadable store skips these columns only — the run keeps its rungs (lasting)."""
    from derive_spec_v2.acts import acts_path
    from derive_spec_v2.acts.evidence import load_context, rule_evidence
    from derive_spec_v2.models.evidence import evidence_path

    directory = run.directory
    handed_off = (directory / STATE_DIRNAME / "handoff.json").is_file()
    if not handed_off and not acts_path(directory).exists() and not evidence_path(directory).exists():
        return
    ctx, findings = load_context(directory)
    if ctx is None:
        named = "acts.json" if any("acts" in f.message for f in findings) else "the evidence context"
        _skip(run, health, f"{named} could not be read; no legacy evidence is joined")
        return
    if not ctx.has_acts_store and not evidence_path(directory).exists():
        return
    try:
        rows = rule_evidence(ctx)
    except UnreadableStoreError as exc:
        _skip(
            run,
            health,
            f"{exc.path.name} is not a readable evidence store ({exc.reason}); no legacy evidence is joined",
        )
        return
    acted = witnessed = 0
    for row in rows:
        if row.act == "none" and not row.results:
            continue
        acted += row.act != "none"
        witnessed += row.act != "none" and row.result("legacy") == "holds"
        item = by_path.get(confirmed.get(row.key, ""))
        if item is None:
            continue
        entry = {"act": row.act}
        entry.update({kind: record.result for kind, record in row.results.items()})
        item.legacyEvidence[f"{directory.name}:{row.key}"] = entry
    run.evidence = {"acted": acted, "witnessed": witnessed}


def _join_sites(
    items: list[TrackerItem], runs: list[TrackerRun], source_root: Path, health: list[Finding]
) -> bool:
    """Attach each file's decision sites with their class (D21): the sites of the newest
    included run that has an inventory; ``cited`` when a confirmed rule of ANY included
    run cites the line, else ``not-a-rule`` when any included run's selectors cover it,
    else ``open``. Returns whether any included run has an inventory. An unreadable
    inventory or dispositions file skips that run's contribution only (lasting)."""
    from derive_spec_v2.models.sites import (
        SiteDispositionsFile,
        load_site_dispositions,
        load_sites,
    )
    from derive_spec_v2.sites import cited_lines, classify

    newest = None
    cited: dict[str, list[tuple[int, int, str]]] = {}
    entries = []
    for run in sorted((r for r in runs if r.included), key=lambda r: (r.created, r.directory.name)):
        try:
            inventory = load_sites(run.directory)
            dispositions = load_site_dispositions(run.directory)
        except UnreadableStoreError as exc:
            _skip(
                run,
                health,
                f"{exc.path.name} is not readable ({exc.reason}); its decision sites are not joined",
            )
            continue
        try:
            catalog = RuleCatalog.model_validate_json(
                (run.directory / ANALYSIS_SUBDIR / RULES_RESULT_FILENAME).read_text(encoding="utf-8")
            )
        except (OSError, ValueError):
            catalog = None
        if catalog is not None and not catalog.partial:
            for path, ranges in cited_lines(catalog, source_root).items():
                cited.setdefault(path, []).extend(
                    (start, end, f"{run.directory.name}:{rule}") for start, end, rule in ranges
                )
        entries.extend(dispositions.entries)
        if inventory is not None:
            newest = inventory
    if newest is None:
        return False
    by_path = {item.path: item for item in items}
    classified, _stale = classify(newest.sites, cited, SiteDispositionsFile(entries=entries))
    for found in classified:
        item = by_path.get(found.site.file)
        if item is not None:
            item.sites.append(
                {"id": found.site.id, "kind": found.site.kind, "class": found.klass, "text": found.site.text}
            )
    return True


def build_rollup(
    config: TrackerConfig,
    runs: list[TrackerRun],
    *,
    stall_minutes: float = DEFAULT_STALL_MINUTES,
    now: float | None = None,
) -> TrackerResult:
    """Inventory + all run joins + per-feature rollups (+ the stall check)."""
    source_name = config.source_root.name
    retired = {entry.run: entry.reason for entry in config.retired}
    for run in runs:
        run.skips.clear()  # this build's skips only
        if run.directory.name in retired:
            run.included, run.retired = False, True
            run.reason = "retired" + (
                f": {retired[run.directory.name]}" if retired[run.directory.name] else ""
            )
    for run in runs:
        if run.included and run.system != source_name:
            run.included = False
            run.reason = f"system '{run.system}' does not match source '{source_name}'"
    items = build_inventory(config.source_root, config.features, config.exclusions)
    health: list[Finding] = []
    anomalies: list[str] = []
    for run in runs:
        if not run.included:
            if not run.retired:  # a retired run is a decision, not a problem
                _skip(run, health, run.reason)
            continue
        join_run(items, run, health, anomalies)
    inventoried = _join_sites(items, runs, config.source_root, health)

    for item in items:
        # verified: every proposed rule carries a passing parity verdict
        proposed = item.rules.get("proposed", [])
        if proposed and all(item.parityVerdicts.get(rid) in PASSING_VERDICTS for rid in proposed):
            item.rules["verified"] = list(proposed)
        ranks = [_rung_rank(rung) for rung in item.rules]
        if item.mined_by:
            ranks.append(_rung_rank("mined"))
        if ranks:
            item.rung = RUNGS[max(ranks)]

    clock = time.time() if now is None else now
    for run in runs:
        if not run.included or run.finished or not run.last_write_epoch:
            continue
        age_minutes = (clock - run.last_write_epoch) / 60
        if age_minutes > stall_minutes:
            run.stalled_minutes = int(age_minutes)
            stage = next((s for s in ("extract", "group", "propose") if run.stages.get(s) != "done"), "?")
            health.append(
                warning(
                    "W_TRACKER_RUN_STALLED",
                    f"{run.directory.name}: no checkpoint or state write for {int(age_minutes)} min "
                    f"(threshold {stall_minutes:g}); stage {stage} is {run.stages.get(stage, '?')}",
                )
            )

    feature_names = (
        [f.name for f in config.features]
        + [
            name
            for name in sorted({n for i in items for n in i.features} - {f.name for f in config.features})
        ]
        + [UNASSIGNED]
    )
    rollups: list[Rollup] = []
    for feature in feature_names:
        members = [
            i
            for i in items
            if not i.excluded
            and (
                (feature == UNASSIGNED and not i.features)
                or (feature != UNASSIGNED and feature in i.features)
            )
        ]
        per_rung = {rung: sum(1 for i in members if i.rung == rung) for rung in RUNGS}
        rules = {rid for i in members for ids in i.rules.values() for rid in ids}
        flagged = {rid for i in members for rid in i.flaggedRuleIds}
        decided = {rid for rid in flagged if any(rid in i.dispositions for i in members)}
        with_verdict = {rid for i in members for rid in i.parityVerdicts}
        evidence = {rid: found for i in members for rid, found in i.legacyEvidence.items()}
        with_act = {rid for rid, found in evidence.items() if found.get("act") != "none"}
        member_sites = [site for i in members for site in i.sites]
        rollups.append(
            Rollup(
                feature=feature,
                files_per_rung=per_rung,
                rules=len(rules),
                callsNeeded=len(flagged),
                decided=len(decided),
                parityDecided=len(rules & with_verdict),
                acted=len(with_act),
                witnessed=sum(1 for rid in with_act if evidence[rid].get("legacy") == "holds"),
                sitesTotal=len(member_sites),
                sitesOpen=sum(1 for site in member_sites if site["class"] == "open"),
                inventoried=inventoried,
            )
        )

    return TrackerResult(
        config=config, items=items, runs=runs, rollups=rollups, health=health, anomalies=anomalies
    )


# ---------------------------------------------------------------------------
# health lint


def health_findings(result: TrackerResult) -> list[Finding]:
    """Run-level warnings plus the input's own staleness lint."""
    findings = list(result.health)
    items = result.items
    for feature in result.config.features:
        if not any(any(matcher(sel)(i.path) for sel in feature.selection) for i in items):
            findings.append(
                warning(
                    "W_TRACKER_STALE_SELECTION",
                    f"feature '{feature.name}': no inventory item matches its selection",
                )
            )
    for exclusion in result.config.exclusions:
        if not any(matcher(exclusion.glob)(i.path) for i in items):
            findings.append(
                warning("W_TRACKER_STALE_EXCLUSION", f"exclusion '{exclusion.glob}' matches no item")
            )
    unassigned = [i.path for i in items if not i.excluded and not i.features]
    for path in unassigned[:20]:
        findings.append(warning("W_TRACKER_UNASSIGNED", f"{path} is in no feature"))
    if len(unassigned) > 20:
        findings.append(
            warning("W_TRACKER_UNASSIGNED", f"… and {len(unassigned) - 20} more unassigned items")
        )
    discovered = {run.directory.name for run in result.runs}
    for entry in result.config.retired:
        if entry.run not in discovered:
            findings.append(
                warning(
                    "W_TRACKER_STALE_RETIRED",
                    f"tracker.toml retires '{entry.run}', but no such run sits beside the tracker home",
                    element=entry.run,
                )
            )
    for signoff in result.config.signoffs:
        dates = {i.changed_at for i in items if signoff.feature in i.features and i.changed_at}
        newest = max(dates, default="")
        if newest and newest > signoff.when:
            findings.append(
                warning(
                    "W_TRACKER_SIGNOFF_STALE",
                    f"feature '{signoff.feature}' was signed off {signoff.when} "
                    f"but a run touched it {newest}",
                )
            )
    return findings


# ---------------------------------------------------------------------------
# init (the only writer of tracker.toml)


def seed_features(source_root: Path) -> list[Feature]:
    """One feature per top-level source directory that contains minable files."""
    features: list[Feature] = []
    for entry in sorted(source_root.iterdir()):
        if not entry.is_dir() or entry.name in SKIP_DIRS or entry.name.startswith("."):
            continue
        if not any(p.suffix.lower() in SOURCE_EXT for p in entry.rglob("*") if p.is_file()):
            continue
        features.append(Feature(name=entry.name, selection=[f"{entry.name}/*"]))
    return features


def render_tracker_toml(source_root: Path, features: list[Feature]) -> str:
    lines = [
        "# derive-spec extraction tracker — the only hand-edited file in this home.",
        "# Generated views (STATUS.md, features/, data/) carry DO-NOT-EDIT banners.",
        "",
        "[source]",
        f'root = "{source_root}"',
        "",
        "# Feature slices of the estate: name, optional area, selection globs over",
        "# repo-relative paths (a plain name also matches what lies beneath it).",
    ]
    for feature in features:
        lines += ["", "[[features]]", f'name = "{feature.name}"']
        if feature.area:
            lines.append(f'area = "{feature.area}"')
        lines.append("selection = [" + ", ".join(f'"{s}"' for s in feature.selection) + "]")
    lines += [
        "",
        "# Excluded files stay visible in data/tracker.json with their reason.",
        "# [[exclusions]]",
        '# glob = "generated/*"',
        '# reason = "machine-generated code"',
        "",
        "# Per-feature sign-offs: feature + date (YYYY-MM-DD). Health flags a sign-off",
        "# older than the newest run touching the feature.",
        "# [[signoffs]]",
        '# feature = "' + (features[0].name if features else "feature") + '"',
        '# when = "2026-01-01"',
        "",
        "# Retired runs leave the ladder (still listed, marked retired) — e.g. a run a",
        "# re-derivation replaced. Retire by run directory name.",
        "# [[retired]]",
        '# run = "my-system-2026-11-01"',
        '# reason = "superseded by my-system-2026-11-06"',
        "",
    ]
    return "\n".join(lines)
