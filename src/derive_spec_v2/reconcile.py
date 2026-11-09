"""Handoff reconciliation — what the operator did to each handed-off behavior.

Zero runner calls, nothing written. A handed-off run's frozen change copies are
the baseline; the linked target's `legacy-port` changes are the working copies.
Both are read by the same readers (requirement blocks and acceptance entries,
whitespace runs collapsed), paired by evidence key, and every key is classified
by which file changed:

    requirement and entry changed → correction     (legacy was misread)
    requirement only              → deviation      (needs a `change` disposition)
    entry only                    → evidence-only  (W_HANDOFF_SPEC_STALE, unless only its Citation: changed)
    both removed, change deleted  → refuted
    requirement removed           → omitted        (needs a `skip` disposition)
    new key / hand-written change → added
    nothing changed               → untouched

Entries that differ from the baseline have their citations checked against
the legacy source (tier `resolved` or `asserted`); untouched derived entries
keep tier `verified`. Parity, `packet set`, and the tracker read the same
result, so the classification exists in one place.

This module imports models only, so parity and the tracker can use it without
an import cycle through the handoff package.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from derive_spec_v2.findings import Finding, error, warning
from derive_spec_v2.gitinfo import file_at_commit
from derive_spec_v2.models.disposition import DispositionEntry, latest_answers, load_store
from derive_spec_v2.models.handoff import HandoffRecord, load_record, resolve_run_dir
from derive_spec_v2.models.rules import CITATION_RANGE_RE, RuleCard
from derive_spec_v2.models.state import RunStateDoc
from derive_spec_v2.spec_grammar import KEY_PATTERN as KEY_PATTERN  # re-exported (parity.ledger)
from derive_spec_v2.spec_grammar import KEY_RE as _KEY_RE
from derive_spec_v2.spec_grammar import REQUIREMENT_RE as _REQUIREMENT_RE
from derive_spec_v2.spec_grammar import LegacyRef, is_legacy_line, read_line, requirement_keys
from derive_spec_v2.state import STATE_DIRNAME, STATE_FILENAME
from derive_spec_v2.textio import Fences, sha256_text

PORT_SCHEMA = "legacy-port"
ACCEPTANCE_REL = "tests/acceptance.md"
CLASSES = ("untouched", "correction", "deviation", "evidence-only", "omitted", "refuted", "added")
MOVED = "moved"  # a target-wide judgment (Reconciliation.judged), never a per-change class
REMOVED = "removed"  # the location of a recorded export found nowhere in the target (D24)
TIERS = ("verified", "resolved", "asserted")

_HAND_KEY_RE = re.compile(r"^(?P<change>[a-z0-9][a-z0-9-]*)/h\d+$")
_SCENARIO_RE = re.compile(r"^####\s+Scenario:\s*(?P<name>.+?)\s*$")
_ENTRY_RE = re.compile(r"^##\s+(?P<key>\S+)\s+[—–-]\s+(?P<name>.+?)\s*$")
_LABELS = {
    "given": "Given:",
    "when": "When:",
    "then": "Then:",
    "edge": "Edge cases:",
    "citation": "Citation:",
}
# pointer lines (D10): read onto the entry, never part of its hash or its compared text
_POINTER_LABELS = {"anchor": "Anchor:", "also_cited": "Also cited:"}
_ARCHIVED_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-(?P<id>.+)$")
# a thematic break ends a block: what follows it (a hand-added checklist, notes) is not the entry
_BREAK_RE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")


def _ends_block(line: str) -> bool:
    return line.startswith("## ") or line.startswith("# ") or bool(_BREAK_RE.match(line))


# ---------------------------------------------------------------------------
# normalization and the scenario hash


def normalize(text: str) -> str:
    """Whitespace runs collapsed: re-wrapping a paragraph is not an edit."""
    return " ".join(text.split())


def _edge_text(edge: str) -> str:
    text = normalize(edge)
    return "" if text.lower() == "none" else text


def _citation_text(citation: str) -> str:
    return normalize(citation).strip("`").strip()


def scenario_hash(given: str, when: str, then: str, edge_cases: str, citation: str) -> str:
    """sha256 of a scenario's normalized Given/When/Then/edge cases/citation.

    One normalization for both sources — a catalog rule and the acceptance entry
    prepare rendered from it hash the same, so an untouched rule keeps its hash
    across a handoff.
    """
    parts = [
        normalize(given),
        normalize(when),
        normalize(then),
        _edge_text(edge_cases),
        _citation_text(citation),
    ]
    return sha256_text("\x1f".join(parts))


def catalog_scenario(rule: RuleCard) -> dict[str, Any]:
    """A rule card as a parity scenario (the shape scenarios.json carries)."""
    edge = "; ".join(rule.edgeCases)
    return {
        "key": rule.ruleId or "",
        "given": rule.given,
        "act": rule.when,
        "expected": rule.then,
        "edgeCases": list(rule.edgeCases),
        "citation": rule.source,
        "anchor": rule.anchor,
        "alsoCited": [c for c in (_citation_text(x) for x in rule.alsoCited) if c and c != rule.source],
        "hash": scenario_hash(rule.given, rule.when, rule.then, edge, rule.source),
    }


# ---------------------------------------------------------------------------
# readers


@dataclass(frozen=True)
class Requirement:
    name: str
    keys: tuple[str, ...]
    text: str  # the normalized block: heading through its scenarios
    path: str = ""  # spec file, change-relative
    scenarios: tuple[str, ...] = ()  # `#### Scenario:` names, whitespace-collapsed, in order (ledger rows)
    # `**Legacy**:` lines: evidence beside the requirement, never part of its text (D4)
    legacy: tuple[LegacyRef, ...] = ()


@dataclass(frozen=True)
class Entry:
    key: str
    name: str
    given: str
    when: str
    then: str
    edge: str
    citation: str
    text: str  # the normalized entry: heading through its last line, pointer lines left out
    anchor: str = ""  # `Anchor:` — the enclosing function/method/class (D10)
    also_cited: str = ""  # `Also cited:` — further ranges, as written
    claim: str = ""  # `text` without its `Citation:` line: what the entry says, not where (D9)

    @property
    def hash(self) -> str:
        return scenario_hash(self.given, self.when, self.then, self.edge, self.citation)

    def scenario(self) -> dict[str, Any]:
        edge = _edge_text(self.edge)
        return {
            "key": self.key,
            "given": normalize(self.given),
            "act": normalize(self.when),
            "expected": normalize(self.then),
            "edgeCases": [part.strip() for part in edge.split("; ") if part.strip()] if edge else [],
            "citation": _citation_text(self.citation),
            "anchor": normalize(self.anchor),
            "alsoCited": [c for c in (_citation_text(part) for part in self.also_cited.split(";")) if c],
            "hash": self.hash,
        }


def read_requirements(text: str, path: str = "") -> list[Requirement]:
    """Every `### Requirement:` block, through its scenarios, up to the next requirement or section."""
    blocks: list[Requirement] = []
    current: list[str] | None = None
    name = ""

    scenarios: list[str] = []
    legacy: list[LegacyRef] = []

    def close() -> None:
        if current is not None:
            blocks.append(
                Requirement(
                    name=name,
                    keys=requirement_keys(name),
                    text=normalize("\n".join(current)),
                    path=path,
                    scenarios=tuple(scenarios),
                    legacy=tuple(legacy),
                )
            )

    fences = Fences()
    for line in text.splitlines():
        if fences.inside(line):
            if current is not None:
                current.append(line)
            continue
        match = _REQUIREMENT_RE.match(line)
        if match:
            close()
            name, current, scenarios, legacy = match.group("name"), [line], [], []
        elif _ends_block(line):
            close()
            current = None
        elif current is not None and is_legacy_line(line):
            ref = read_line(line)
            if ref is not None:
                legacy.append(ref)
        elif current is not None:
            current.append(line)
            if (scenario := _SCENARIO_RE.match(line)) is not None:
                scenarios.append(normalize(scenario.group("name")))
    close()
    return blocks


def read_entries(text: str) -> list[Entry]:
    """Every `## <KEY> — <name>` acceptance entry with its five labeled fields."""
    entries: list[Entry] = []
    key = name = ""
    lines: list[str] | None = None

    def close() -> None:
        if lines is None:
            return
        labels = {**_LABELS, **_POINTER_LABELS}
        fields: dict[str, list[str]] = {label: [] for label in labels}
        compared: list[str] = [lines[0]]  # the entry text without its pointer lines
        claimed: list[str] = [lines[0]]  # ... and without its citation (D9)
        current: str | None = None
        fences = Fences()
        for line in lines[1:]:
            stripped = line.strip()
            fenced = fences.inside(line)
            label = None if fenced else next((k for k, v in labels.items() if stripped.startswith(v)), None)
            if label is not None:
                current = label
                fields[label].append(stripped[len(labels[label]) :])
            elif current is not None and stripped:
                fields[current].append(stripped)
            if current not in _POINTER_LABELS:
                compared.append(line)
                if current != "citation":
                    claimed.append(line)
        entries.append(
            Entry(
                key=key,
                name=name,
                **{label: normalize(" ".join(parts)) for label, parts in fields.items()},
                text=normalize("\n".join(compared)),
                claim=normalize("\n".join(claimed)),
            )
        )

    fences = Fences()
    for line in text.splitlines():
        if fences.inside(line):
            if lines is not None:
                lines.append(line)
        elif _ends_block(line):
            close()
            lines = None
            match = _ENTRY_RE.match(line)
            if match and _KEY_RE.match(match.group("key")):
                key, name, lines = match.group("key"), match.group("name"), [line]
        elif lines is not None:
            lines.append(line)
    close()
    return entries


@dataclass
class ChangeText:
    """One change directory as the readers see it."""

    requirements: list[Requirement] = field(default_factory=list)
    entries: list[Entry] = field(default_factory=list)
    has_acceptance: bool = False

    def requirement_texts(self, key: str) -> list[str]:
        return sorted(req.text for req in self.requirements if key in req.keys)

    def entry(self, key: str) -> Entry | None:
        return next((entry for entry in self.entries if entry.key == key), None)

    def keys(self) -> set[str]:
        return {key for req in self.requirements for key in req.keys} | {entry.key for entry in self.entries}


def _read(path: Path) -> str:
    """A change file as text: operators edit target files with any editor, so a byte
    that is not UTF-8 reads as U+FFFD instead of failing the whole check."""
    return path.read_text(encoding="utf-8", errors="replace")


def read_change(change_dir: Path) -> ChangeText:
    result = ChangeText()
    specs = change_dir / "specs"
    if specs.is_dir():
        for spec in sorted(specs.rglob("spec.md")):
            rel = spec.relative_to(change_dir).as_posix()
            result.requirements.extend(read_requirements(_read(spec), rel))
    acceptance = change_dir / ACCEPTANCE_REL
    if acceptance.is_file():
        result.has_acceptance = True
        result.entries = read_entries(_read(acceptance))
    return result


# ---------------------------------------------------------------------------
# key pairing


def key_findings(change_id: str, change: ChangeText) -> list[Finding]:
    """E_HANDOFF_KEY for every way a change's requirements and entries fail to pair.

    A key may be carried by several requirements (ds2's drafts do this), and one
    requirement may carry several keys; only a second entry for a key is a
    duplicate.
    """
    findings: list[Finding] = []

    def flag(key: str, message: str) -> None:
        findings.append(error("E_HANDOFF_KEY", f"{change_id}: {message}", element=key or change_id))

    for req in change.requirements:
        if not req.keys:
            flag("", f"requirement '{req.name}' carries no evidence key (`(RULE-NNN)` or `({change_id}/hN)`)")
    seen: set[str] = set()
    for entry in change.entries:
        if entry.key in seen:
            flag(entry.key, f"{entry.key} has more than one acceptance entry")
        seen.add(entry.key)
    for key in sorted(change.keys()):
        hand = _HAND_KEY_RE.match(key)
        if hand and hand.group("change") != change_id:
            flag(key, f"hand key {key} belongs to {hand.group('change')}, not {change_id}")
    for req in change.requirements:
        for key in req.keys:
            if key not in seen:
                flag(key, f"requirement '{req.name}' has no acceptance entry for {key}")
    return findings


# ---------------------------------------------------------------------------
# discovery: port changes in the target, the run/target pair


@dataclass(frozen=True)
class PortChangeDir:
    change_id: str
    location: str  # active | archived | removed
    directory: Path


def change_schema(change_dir: Path) -> str:
    path = change_dir / ".openspec.yaml"
    if not path.is_file():
        return ""
    for line in _read(path).splitlines():
        if line.startswith("schema:"):
            return line.split(":", 1)[1].strip().strip("'\"")
    return ""


def discover_port_changes(target: Path) -> list[PortChangeDir]:
    """Every `legacy-port` change in the target, active or archived (`<date>-<id>`)."""
    changes = target / "openspec" / "changes"
    found: list[PortChangeDir] = []
    if not changes.is_dir():
        return found
    for entry in sorted(changes.iterdir()):
        if entry.is_dir() and entry.name != "archive" and not entry.name.startswith("."):
            if change_schema(entry) == PORT_SCHEMA:
                found.append(PortChangeDir(entry.name, "active", entry))
    archive = changes / "archive"
    if archive.is_dir():
        for entry in sorted(archive.iterdir()):
            match = _ARCHIVED_RE.match(entry.name)
            if entry.is_dir() and match and change_schema(entry) == PORT_SCHEMA:
                found.append(PortChangeDir(match.group("id"), "archived", entry))
    return found


def _present_change_ids(target: Path) -> set[str]:
    """Every change id with a directory in the target, active or archived, whatever its schema."""
    changes = target / "openspec" / "changes"
    if not changes.is_dir():
        return set()
    present = {entry.name for entry in changes.iterdir() if entry.is_dir() and entry.name != "archive"}
    archive = changes / "archive"
    if archive.is_dir():
        present |= {
            match.group("id")
            for entry in archive.iterdir()
            if entry.is_dir() and (match := _ARCHIVED_RE.match(entry.name))
        }
    return present


@dataclass
class Pair:
    """A handed-off run and its target, resolved from either end."""

    run_dir: Path
    target: Path
    state: RunStateDoc
    record: HandoffRecord


def resolve_pair(path: Path) -> tuple[Pair | None, list[Finding]]:
    """A run holding a handoff record, or a target holding `.derive-spec/run.json`."""
    path = Path(path).expanduser()
    if (path / STATE_DIRNAME / STATE_FILENAME).is_file():
        run_dir, target = path, None
    else:
        resolved, findings = resolve_run_dir(path)
        if resolved is None:
            return None, findings
        if resolved == path:
            return None, [
                error(
                    "E_CONFIG",
                    f"{path} is neither a run directory nor a handed-off target (no .derive-spec/run.json)",
                    where=str(path),
                )
            ]
        run_dir, target = resolved, path
    try:
        state = RunStateDoc.model_validate_json(
            (run_dir / STATE_DIRNAME / STATE_FILENAME).read_text(encoding="utf-8")
        )
        record = load_record(run_dir)
    except (OSError, ValueError) as exc:
        return None, [error("E_CONFIG", f"unreadable run state or handoff record: {exc}", where=str(run_dir))]
    if record is None:
        return None, [
            error(
                "E_CONFIG",
                f"run {run_dir} has no handoff record; hand it off first: "
                f"ds2 handoff export {run_dir} --into <target>",
                where=str(run_dir),
            )
        ]
    if target is None:
        target = Path(record.target)
        if not (target / "openspec").is_dir():
            return None, [
                error(
                    "E_CONFIG",
                    f"the handoff target {target} holds no openspec/ workspace (moved or deleted?); "
                    f"run the check from the target's current location",
                    where=str(run_dir),
                )
            ]
    return Pair(run_dir=run_dir.resolve(), target=target.resolve(), state=state, record=record), []


# ---------------------------------------------------------------------------
# citations


def _legacy_file(root: Path, rel: str) -> Path | None:
    """The file ``rel`` names inside the legacy root, or None (absolute, outside, missing)."""
    if Path(rel).is_absolute():
        return None
    resolved = (root / rel).resolve()
    return resolved if resolved.is_relative_to(root.resolve()) and resolved.is_file() else None


def _free_ranges(citation: str, root: Path | None) -> list[tuple[str, int, int, str]]:
    """Every range of a free-text citation (an acceptance entry's `Citation:` line)
    as (path, start, end, the range as written after the path).

    The shared reader captures everything since the previous range, so prose may
    lead a path (`see a.py:1-3`, `a.py:1-3 and b.py:5-6`) and a path may hold
    spaces (`Order Entry/Pricing (v2).bas:3-9`). With a legacy root, the capture
    whole, then with its leading words dropped one at a time, until a candidate
    names a file there; otherwise (no root, or no such file) its last word — the
    reading from before paths could hold spaces. A catalog citation is one
    validated citation and needs none of this (``models.rules.citation_range``)."""
    found = []
    for match in CITATION_RANGE_RE.finditer(_citation_text(citation)):
        words = match.group("path").split()
        rel = words[-1]
        if root is not None:
            candidates = (" ".join(words[i:]) for i in range(len(words)))
            rel = next((c for c in candidates if _legacy_file(root, c) is not None), rel)
        written = match.group(0)[len(match.group("path")) :]
        found.append(
            (rel, int(match.group("start")), int(match.group("end") or match.group("start")), written)
        )
    return found


def unresolved_ranges(
    citation: str, root: Path, line_counts: dict[Path, int] | None = None, commit: str = ""
) -> list[str]:
    """The cited ranges that do not resolve: a relative path inside the legacy
    source root, an existing file, `start ≤ end ≤` its line count. Empty = resolved.
    Each is reported as the path it was read as plus its range. With a recorded
    ``commit``, a range the working tree fails is tried against that commit's copy
    of the file (D9)."""
    return resolve_ranges(citation, root, line_counts, commit)[0]


def resolve_ranges(
    citation: str, root: Path, line_counts: dict[Path, int] | None = None, commit: str = ""
) -> tuple[list[str], str]:
    """``(unresolved ranges, resolved_at)`` where ``resolved_at`` is ``"tree"`` when the
    working tree resolved every range, ``"commit"`` when at least one needed the recorded
    commit, and ``""`` when any range stays unresolved."""
    ranges = _free_ranges(citation, root)
    if not ranges:
        return [_citation_text(citation) or "(no citation)"], ""
    counts = line_counts if line_counts is not None else {}
    bad: list[str] = []
    via_commit = False
    for rel, start, end, written in ranges:
        resolved = _legacy_file(root, rel)
        ok = resolved is not None
        if resolved is not None:
            if resolved not in counts:
                counts[resolved] = len(resolved.read_text(encoding="utf-8", errors="replace").splitlines())
            ok = 1 <= start <= end <= counts[resolved]
        if not ok and commit:
            text = file_at_commit(root, commit, Path(rel).as_posix())
            if text is not None and 1 <= start <= end <= len(text.splitlines()):
                ok, via_commit = True, True
        if not ok:
            bad.append(f"{rel}{written}")
    return bad, ("" if bad else "commit" if via_commit else "tree")


def citation_ranges(citation: str, root: Path | None = None) -> list[tuple[str, int, int]]:
    """Every ``path:start[-end]`` range in a free-text citation, as (posix path,
    start, end); paths resolve against ``root`` when it is known."""
    return [
        (Path(rel).as_posix(), min(start, end), max(start, end))
        for rel, start, end, _written in _free_ranges(citation, root)
    ]


def cited_paths(citation: str, root: Path | None = None) -> list[str]:
    return sorted({Path(rel).as_posix() for rel, _start, _end, _written in _free_ranges(citation, root)})


# ---------------------------------------------------------------------------
# classification


@dataclass
class KeyResult:
    key: str
    classification: str | None  # one of CLASSES; None when the key cannot pair (E_HANDOFF_KEY)
    tier: str | None  # verified | resolved | asserted; None for refuted or unpaired keys
    entry: Entry | None  # the target's entry
    derived: bool  # the run copy carries the key
    in_parity: bool  # part of the parity set (has an entry; not refuted or skip-omitted)
    resolved_at: str = ""  # "tree" | "commit" when the citation check ran and passed (D9)

    @property
    def scenario(self) -> dict[str, Any] | None:
        return self.entry.scenario() if self.entry is not None else None

    def payload(self) -> dict[str, Any]:
        out: dict[str, Any] = {"key": self.key, "classification": self.classification, "tier": self.tier}
        if self.resolved_at:
            out["resolvedAt"] = self.resolved_at
        return out


@dataclass
class PortChange:
    change_id: str
    location: str  # active | archived | removed
    origin: str  # exported | adopted | hand-written
    directory: Path
    keys: dict[str, KeyResult] = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        return {cls: sum(1 for k in self.keys.values() if k.classification == cls) for cls in CLASSES}

    def parity_keys(self) -> dict[str, KeyResult]:
        return {key: result for key, result in self.keys.items() if result.in_parity}

    def payload(self) -> dict[str, Any]:
        return {
            "change": self.change_id,
            "location": self.location,
            "origin": self.origin,
            "keys": [result.payload() for result in self.keys.values()],
            "counts": self.counts(),
        }


@dataclass
class Reconciliation:
    pair: Pair
    changes: list[PortChange] = field(default_factory=list)

    @property
    def findings(self) -> list[Finding]:
        return [finding for change in self.changes for finding in change.findings]

    def counts(self) -> dict[str, int]:
        totals = dict.fromkeys(CLASSES, 0)
        for change in self.changes:
            for cls, count in change.counts().items():
                totals[cls] += count
        return totals

    def archived(self) -> int:
        return sum(1 for change in self.changes if change.location == "archived")

    def judged(self) -> Iterator[tuple[PortChange, str, KeyResult, str | None]]:
        """Every (change, key, result, judgment): the classification the target as a
        whole gives the key — the one rule carry and the tracker share (D24). Per
        change, an unedited move reads as `refuted` where the key left and `added`
        where it arrived; across the target both are `moved`: a derived key some
        port change still holds is not refuted, and a derived key found outside
        its origin change is not added by hand."""
        derived = {key for change in self.changes for key, result in change.keys.items() if result.derived}
        held = {
            key
            for change in self.changes
            for key, result in change.keys.items()
            if result.classification not in (None, "refuted")
        }
        for change in self.changes:
            for key, result in change.keys.items():
                judgment = result.classification
                if (judgment == "refuted" and key in held) or (
                    judgment == "added" and not result.derived and key in derived
                ):
                    judgment = MOVED
                yield change, key, result, judgment

    def classification(self, change_id: str, key: str) -> str | None:
        for change in self.changes:
            if change.change_id == change_id and key in change.keys:
                return change.keys[key].classification
        return None

    def payload(self, change_id: str | None = None) -> dict[str, Any]:
        changes = [c for c in self.changes if change_id is None or c.change_id == change_id]
        totals = dict.fromkeys(CLASSES, 0)
        for change in changes:
            for cls, count in change.counts().items():
                totals[cls] += count
        return {
            "run": str(self.pair.run_dir),
            "runId": self.pair.state.runId,
            "target": str(self.pair.target),
            "changes": [change.payload() for change in changes],
            "counts": totals,
        }


def _classify(key: str, base: ChangeText, current: ChangeText) -> str | None:
    base_reqs, current_reqs = base.requirement_texts(key), current.requirement_texts(key)
    base_entry, current_entry = base.entry(key), current.entry(key)
    if not base_reqs and base_entry is None:
        return "added"
    if not current_reqs and current_entry is None:
        return "refuted"
    if current_entry is None:
        return None  # a requirement whose evidence is gone: E_HANDOFF_KEY, not an intent
    if not current_reqs and base_reqs:
        return "omitted"
    requirement_changed = base_reqs != current_reqs
    entry_changed = base_entry is None or base_entry.text != current_entry.text
    return {
        (False, False): "untouched",
        (True, True): "correction",
        (True, False): "deviation",
        (False, True): "evidence-only",
    }[(requirement_changed, entry_changed)]


def _reconcile_change(
    port: PortChangeDir,
    origin: str,
    base: ChangeText,
    legacy_root: Path,
    answers: dict[str, DispositionEntry],
    line_counts: dict[Path, int],
    legacy_commit: str = "",
) -> PortChange:
    current = read_change(port.directory)
    change = PortChange(
        change_id=port.change_id, location=port.location, origin=origin, directory=port.directory
    )
    change.findings.extend(key_findings(port.change_id, current))
    where = f"{port.change_id}: "
    for key in sorted(base.keys() | current.keys()):
        cls = _classify(key, base, current)
        entry = current.entry(key)
        base_entry = base.entry(key)
        answer = answers.get(key)
        tier: str | None = None
        resolved_at = ""
        if cls not in (None, "refuted") and entry is not None:
            if base_entry is not None and base_entry.text == entry.text:
                tier = "verified"
            else:
                cited = entry.citation + (f" {entry.also_cited}" if entry.also_cited else "")
                bad, resolved_at = resolve_ranges(cited, legacy_root, line_counts, legacy_commit)
                tier = "asserted" if bad else "resolved"
                if bad:
                    change.findings.append(
                        warning(
                            "W_CITATION_UNRESOLVED",
                            f"{where}{key} cites {', '.join(bad)}, which does not resolve inside "
                            f"the legacy source {legacy_root}",
                            element=key,
                        )
                    )
        if cls == "deviation" and (answer is None or answer.disposition != "change"):
            change.findings.append(
                warning(
                    "W_HANDOFF_DEVIATION_UNBACKED",
                    f"{where}{key}'s requirement changed but its evidence did not (a deviation); "
                    f"record why: ds2 packet set <target> {key} change --note <why>",
                    element=key,
                )
            )
        elif cls == "omitted" and (answer is None or answer.disposition != "skip"):
            change.findings.append(
                warning(
                    "W_HANDOFF_DEVIATION_UNBACKED",
                    f"{where}{key}'s requirement was removed but its evidence kept (an omission); "
                    f"record why: ds2 packet set <target> {key} skip --note <why>",
                    element=key,
                )
            )
        elif cls == "evidence-only" and (base_entry is None or base_entry.claim != entry.claim):
            # D9: an edit confined to the `Citation:` line leaves nothing stale in the
            # requirement (its text names no legacy path); the spec's own copy of the
            # range, a `**Legacy**:` line, is checked by the drift check below
            change.findings.append(
                warning(
                    "W_HANDOFF_SPEC_STALE",
                    f"{where}{key}'s acceptance entry was corrected but its requirement was not",
                    element=key,
                )
            )
        skip_omitted = cls == "omitted" and answer is not None and answer.disposition == "skip"
        change.keys[key] = KeyResult(
            key=key,
            classification=cls,
            tier=tier,
            entry=entry,
            derived=bool(base.requirement_texts(key)) or base_entry is not None,
            in_parity=entry is not None and cls not in (None, "refuted") and not skip_omitted,
            resolved_at=resolved_at,
        )
    change.findings.extend(_legacy_drift(port.change_id, current, legacy_root))
    return change


def _ranges_text(ranges: set[tuple[str, int, int]]) -> str:
    return ", ".join(f"{path}:{start}-{end}" for path, start, end in sorted(ranges)) or "no range"


def _legacy_drift(change_id: str, current: ChangeText, legacy_root: Path) -> list[Finding]:
    """D5: every `**Legacy**:` line of the change's current specs against its key's
    acceptance entry — ranges compared as sets (order, repeats, and the anchor
    ignored). A line naming no key, or a key its requirement does not end with, is
    drift; a key with no entry is already E_HANDOFF_KEY and gets nothing here."""
    findings: list[Finding] = []
    where = f"{change_id}: "
    for requirement in current.requirements:
        for ref in requirement.legacy:
            if not ref.key or ref.key not in requirement.keys:
                named = ref.key or "no key"
                findings.append(
                    warning(
                        "W_SPEC_CITATION_DRIFT",
                        f'{where}requirement "{requirement.name}" holds a legacy line naming {named}, '
                        f"which the requirement does not end with: {ref.line}",
                        element=ref.key or requirement.name,
                    )
                )
                continue
            entry = current.entry(ref.key)
            if entry is None:
                continue
            line_ranges = {r for span in ref.ranges for r in citation_ranges(span, legacy_root)}
            cited = entry.citation + (f"; {entry.also_cited}" if entry.also_cited else "")
            entry_ranges = set(citation_ranges(cited, legacy_root))
            if line_ranges != entry_ranges:
                findings.append(
                    warning(
                        "W_SPEC_CITATION_DRIFT",
                        f"{where}{ref.key}'s legacy line names {_ranges_text(line_ranges)} but its "
                        f"acceptance entry names {_ranges_text(entry_ranges)}; "
                        "update the line with the entry",
                        element=ref.key,
                    )
                )
    return findings


def reconcile(pair: Pair) -> Reconciliation:
    """Classify every key of every port change in the target. Reads only.

    A recorded export (exported or adopted) found neither under `changes/` nor the
    archive is a `removed` port change: read as empty, so each key of its run copy
    is `refuted` there (and `moved` across the target when another change holds it)."""
    result = Reconciliation(pair=pair)
    answers = latest_answers(load_store(pair.run_dir))
    exports = {export.changeId: export for export in pair.record.exports}
    legacy_root = Path(pair.state.source).expanduser()
    legacy_commit = pair.state.sourceSnapshot.commit  # D9: the fallback for a moved working tree
    line_counts: dict[Path, int] = {}

    def origin_and_base(change_id: str) -> tuple[str, ChangeText]:
        export = exports.get(change_id)
        if export is None:
            return "hand-written", ChangeText()
        origin = "adopted" if export.adopted else "exported"
        return origin, read_change(pair.run_dir / "openspec" / "changes" / change_id)

    for port in discover_port_changes(pair.target):
        origin, base = origin_and_base(port.change_id)
        result.changes.append(
            _reconcile_change(port, origin, base, legacy_root, answers, line_counts, legacy_commit)
        )
    present = _present_change_ids(pair.target)
    for change_id in sorted(set(exports) - present):
        port = PortChangeDir(change_id, REMOVED, pair.target / "openspec" / "changes" / change_id)
        origin, base = origin_and_base(change_id)
        result.changes.append(
            _reconcile_change(port, origin, base, legacy_root, answers, line_counts, legacy_commit)
        )
    return result


# ---------------------------------------------------------------------------
# verdict currency (parity status and the tracker share this rule)


def verdict_is_current(
    verdict_hash: str, current_hash: str, *, handed_off: bool, classification: str | None
) -> bool:
    """A verdict counts only for the scenario it witnessed. One recorded before
    hashes existed counts only where nothing could have changed: a run never
    handed off, or an `untouched` key."""
    if verdict_hash:
        return verdict_hash == current_hash
    return not handed_off or classification == "untouched"
