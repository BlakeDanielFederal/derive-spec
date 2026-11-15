"""The disposition packet — generated questions, deterministic labels, recorded answers.

Zero runner calls: the packet is generated from recorded state, a person answers
it in markdown, and ingest records the answers word for word. The marker grammar
is tamper-evident by construction — ingest trusts only what markers delimit.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from derive_spec_v2.extract.pipeline import ANALYSIS_SUBDIR
from derive_spec_v2.findings import Finding, error
from derive_spec_v2.group import GROUPINGS_FILENAME, load_catalog, partial_finding
from derive_spec_v2.models.carry import CarryItem, CarryPlan, load_carry
from derive_spec_v2.models.disposition import (
    CarriedFrom,
    DispositionEntry,
    UnreadableStoreError,
    latest_answers,
    load_store,
    now_iso,
    stale_ids,
)
from derive_spec_v2.models.grouping import GroupingsFile
from derive_spec_v2.models.rules import RuleCard, RuleCatalog
from derive_spec_v2.textio import one_line, sha256_text

PACKET_FILENAME = "DISPOSITION_PACKET.md"

_HEADER_BEGIN = "<!-- ds2:packet header begin -->"
_HEADER_END = "<!-- ds2:packet header end -->"
_MARKER_RE = re.compile(r"<!--\s*ds2:(?P<kind>item|notes):(?P<id>\S+) (?P<side>begin|end)\s*-->")
_BULK_RE = re.compile(
    r"<!--\s*ds2:bulk:(?P<ids>[^\n]*?) begin\s*-->\n?(?P<text>.*?)<!--\s*ds2:bulk:[^\n]*? end\s*-->",
    re.DOTALL,
)
_BOX_RE = re.compile(r"^\s*-\s*\[([ xX])\]\s*(.+?)\s*$", re.MULTILINE)
_BULK_PREFIX = "BULK:"
_OPTIONS = ("keep", "change", "skip", "not-sure")
_BULK_OPTIONS = ("keep all", "not-sure all")


# ---------------------------------------------------------------------------
# deterministic flagging


def labels_for(
    rule: RuleCard, coverage: Any, carried_from: str | None = None, contradiction: str | None = None
) -> list[str]:
    """Why a rule needs a person — derived, never invented. ``contradiction`` is legacy's
    reason when the rule's current legacy evidence is `contradicts` (None otherwise)."""
    labels: list[str] = []
    if rule.suspectedDefect:
        labels.append(f"possible legacy bug: keep or fix — suspected defect: {rule.suspectedDefect}")
    if rule.confidence != "High":
        question = rule.smeQuestion or "confirm this rule with someone who knows the system"
        labels.append(f"confirm as described — SME question: {question}")
    if rule.priority == "P0" and rule.name in (coverage.p0Unjudged if coverage else []):
        labels.append("the P0 panel did not judge this rule")
    if contradiction is not None:
        reason = contradiction or "an expectation drafted from its THEN failed on legacy"
        labels.append(f"legacy contradicts this rule: {reason}")
    if carried_from:
        labels.append(f"carried from run {carried_from}")
    return labels


def needs_call(
    rule: RuleCard,
    coverage: Any,
    carried: set[str] | frozenset[str] = frozenset(),
    contradicted: set[str] | frozenset[str] | dict[str, str] = frozenset(),
) -> bool:
    """The one rule for "a person must decide this": a label, answers or judgments
    carried onto it from a prior run (``carry.json``), or a current `contradicts` from the
    legacy check (``contradicted``, from ``contradicted_keys``). Item selection,
    ``packet status``, ``W_PACKET_OPEN``, and the tracker's calls column all use it."""
    rule_id = rule.ruleId or ""
    return bool(labels_for(rule, coverage)) or rule_id in carried or rule_id in contradicted


def _evidence_rows(output_dir: Path) -> tuple[list[Any] | None, list[Finding]]:
    """The run's per-rule legacy evidence (``acts.evidence.rule_evidence``), read only when
    the run has an acts or evidence store; [] without one. None with the findings when a
    store or its context cannot be read — never read as "no evidence"."""
    from derive_spec_v2.acts.evidence import has_stores, load_context, rule_evidence

    if not has_stores(output_dir):
        return [], []
    ctx, findings = load_context(output_dir)
    if ctx is None:
        return None, findings
    try:
        return rule_evidence(ctx), []
    except UnreadableStoreError as exc:
        return None, [exc.finding]


def _contradicted(rows: list[Any]) -> dict[str, str]:
    return {row.key: row.results["legacy"].reason for row in rows if row.result("legacy") == "contradicts"}


def contradicted_keys(output_dir: Path) -> tuple[dict[str, str], list[Finding]]:
    """Rules whose CURRENT legacy evidence is `contradicts`, with legacy's reason (add-ds2-skills
    D17: a contradiction needs a person even on a rule nothing else flagged). Empty for a run
    without acts or evidence stores; the findings name a store that cannot be read."""
    rows, findings = _evidence_rows(output_dir)
    return (_contradicted(rows) if rows is not None else {}), findings


def carried_ids(output_dir: Path) -> set[str]:
    plan = load_carry(output_dir)
    return set(plan.by_rule()) if plan else set()


# ---------------------------------------------------------------------------
# carried items (a prior run's answers, offered back for confirmation)

_JUDGMENT_TEXT = {
    "refuted": "the prior run's operator refuted the rule at these lines",
    "correction": "the prior run's operator corrected the rule at these lines",
    "evidence-only": "the prior run's operator corrected the evidence at these lines, not the requirement",
    "added": "this run found what the prior run's operator added by hand",
}


def _safe(value: object, limit: int = 300) -> str:
    """Untrusted run text as one line, unable to open or close a packet marker."""
    text = one_line(value, limit)
    while "<!--" in text or "-->" in text:  # a run of dashes re-forms the pair: repeat
        text = text.replace("<!--", "<!-").replace("-->", "->")
    return text


def _safe_note(note: str) -> str:
    """A recorded or carried note for a notes region: kept line for line, but
    unable to close a comment, so it can neither end its region nor forge a marker."""
    while "-->" in note:
        note = note.replace("-->", "->")
    return note


def prefill(item: CarryItem) -> tuple[str, str]:
    """(disposition to tick, note to pre-fill) — a tick only when every carried
    answer agrees; a note only when exactly one distinct note was recorded."""
    answers = item.answers()
    dispositions = {source.disposition for source in answers}
    if len(dispositions) != 1:
        return "", ""
    notes = {source.note for source in answers}
    return dispositions.pop() or "", notes.pop() if len(notes) == 1 else ""


def _carried_lines(rule: RuleCard, item: CarryItem, from_run: str) -> list[str]:
    lines = [f"Carried from run {_safe(from_run)} — the same lines, read again; the readings may differ:"]
    for source in item.sources:
        parts = [f"  - {_safe(source.key)}"]
        if source.name:
            parts.append(f"“{_safe(source.name, 120)}”")
        if source.disposition:
            note = f": {_safe(source.note, 300)}" if source.note else ""
            parts.append(f"— answered **{_safe(source.disposition)}**{note}")
        lines.append(" ".join(parts))
        if source.given or source.when or source.then:
            lines.append(
                f"    reading: Given {_safe(source.given, 160)} · When {_safe(source.when, 160)} · "
                f"Then {_safe(source.then, 160)} (`{_safe(source.citation, 80)}`)"
            )
        if source.judgment:
            lines.append(f"    flag: {_safe(_JUDGMENT_TEXT.get(source.judgment, source.judgment))}")
    lines.append(
        f"This run reads: Given {_safe(rule.given, 160)} · When {_safe(rule.when, 160)} · "
        f"Then {_safe(rule.then, 160)}"
    )
    return lines


# ---------------------------------------------------------------------------
# packet build


def _item_block(
    rule: RuleCard,
    labels: list[str],
    answer: DispositionEntry | None,
    carried: CarryItem | None = None,
    from_run: str = "",
) -> str:
    checked = answer.disposition if answer else ""
    note = (answer.note if answer else "").rstrip()
    if answer is None and carried is not None:
        checked, note = prefill(carried)  # recorded answers always win over carried ones
    boxes = "\n".join(f"- [{'x' if checked == option else ' '}] {option}" for option in _OPTIONS)
    return "\n".join(
        [
            f"<!-- ds2:item:{rule.ruleId} begin -->",
            f"### {rule.ruleId} — {_safe(rule.name)}",
            f"{_safe(rule.category)} | {_safe(rule.priority)} | `{_safe(rule.source)}` | "
            f"confidence {_safe(rule.confidence)}",
            *(f"- Needs a person: **{_safe(label, 1000)}**" for label in labels),
            *(_carried_lines(rule, carried, from_run) if carried is not None else []),
            boxes,
            "Notes (word for word):",
            f"<!-- ds2:notes:{rule.ruleId} begin -->",
            _safe_note(note),
            f"<!-- ds2:notes:{rule.ruleId} end -->",
            f"<!-- ds2:item:{rule.ruleId} end -->",
        ]
    )


def _bulk_block(slug: str, clean: list[RuleCard]) -> str:
    """The group's one question for its unanswered clean rules (an answered rule
    is listed on its own, so a bulk tick never overwrites an answer it does not show)."""
    ids = " ".join(rule.ruleId or "" for rule in clean)
    item_id = f"{_BULK_PREFIX}{slug}"
    boxes = "\n".join(f"- [ ] {option}" for option in _BULK_OPTIONS)
    return "\n".join(
        [
            f"<!-- ds2:item:{item_id} begin -->",
            f"### Bulk — the remaining {len(clean)} rule(s) of this group are clean and confirmed",
            "They need no individual call; answer for all of them together.",
            f"Ids: {', '.join(rule.ruleId or '' for rule in clean)}",
            f"<!-- ds2:bulk:{ids} begin -->",
            f"<!-- ds2:bulk:{ids} end -->",
            boxes,
            "Notes (word for word):",
            f"<!-- ds2:notes:{item_id} begin -->",
            "",
            f"<!-- ds2:notes:{item_id} end -->",
            f"<!-- ds2:item:{item_id} end -->",
        ]
    )


@dataclass
class _Selection:
    """What a packet shows, per group: the rules listed on their own (needing a
    call, carrying a prior run's answers, or already answered) and the clean rest.
    ``packet build`` renders it; ``packet items`` reports it as data."""

    catalog: RuleCatalog
    answers: dict[str, DispositionEntry]
    plan: CarryPlan | None
    carried: dict[str, CarryItem]
    groups: list[tuple[Any, list[RuleCard], list[RuleCard], list[RuleCard]]]  # group, rules, listed, clean
    calls: set[str]
    contradicted: dict[str, str]  # key -> legacy's reason, for a current `contradicts`
    evidence: list[Any]  # acts.evidence.RuleEvidence rows ([] without stores)


def _select(
    output_dir: Path, group_slug: str | None, plan: CarryPlan | None
) -> tuple[_Selection | None, list[Finding]]:
    try:
        catalog = load_catalog(output_dir)
        groupings = GroupingsFile.model_validate_json(
            (output_dir / ANALYSIS_SUBDIR / GROUPINGS_FILENAME).read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as exc:
        return None, [error("E_CONFIG", f"packet needs a grouped run: {exc}", where=str(output_dir))]
    if (partial := partial_finding(catalog, output_dir)) is not None:
        return None, [partial]

    try:
        answers = latest_answers(load_store(output_dir))
    except UnreadableStoreError as exc:
        return None, [exc.finding]
    rows, evidence_findings = _evidence_rows(output_dir)
    if rows is None:
        return None, evidence_findings
    contradicted = _contradicted(rows)
    if plan is None:
        plan = load_carry(output_dir)
    carried = plan.by_rule() if plan else {}
    groups = groupings.groups
    if group_slug is not None:
        groups = [g for g in groups if g.slug == group_slug]
        if not groups:
            return None, [
                error("E_CONFIG", f"no group '{group_slug}' in GROUPINGS.json", where=str(output_dir))
            ]

    by_id = {rule.ruleId: rule for rule in catalog.confirmed}
    selected = []
    calls: set[str] = set()
    for group in groups:
        rules = [by_id[rid] for rid in group.ruleIds if rid in by_id]
        needing = [r for r in rules if needs_call(r, catalog.coverage, set(carried), contradicted)]
        calls.update(r.ruleId or "" for r in needing)
        listed = [r for r in rules if r in needing or (r.ruleId or "") in answers]
        clean = [r for r in rules if r not in listed]
        selected.append((group, rules, listed, clean))
    return _Selection(catalog, answers, plan, carried, selected, calls, contradicted, rows), []


def build_packet(
    output_dir: Path, group_slug: str | None = None, plan: CarryPlan | None = None
) -> tuple[str | None, list[Finding]]:
    """The generated packet for a run (all groups, or one). Requires GROUPINGS.json.
    Rules needing a call, rules carrying a prior run's answers (``plan``, by default
    the stored ``carry.json``), and rules already answered are listed on their own;
    the rest share the bulk question. Reads only."""
    selection, findings = _select(output_dir, group_slug, plan)
    if selection is None:
        return None, findings
    catalog, answers, plan, carried = selection.catalog, selection.answers, selection.plan, selection.carried
    scope = group_slug or "all groups"
    lines = [
        _HEADER_BEGIN,
        f"system: {_safe(catalog.system)} · scope: {_safe(scope)} · generated: {now_iso()}",
        _HEADER_END,
        "",
        f"# Disposition Packet — {_safe(catalog.system)}",
        "",
        "Answer each item: tick exactly one box (keep / change / skip / not-sure).",
        "`change` and `skip` REQUIRE a note — recorded word for word and followed downstream.",
        "Do not edit the markers.",
        "",
    ]
    flagged_total = 0
    for group, rules, listed, clean in selection.groups:
        lines += [
            f"## Group: {_safe(group.name)} ({_safe(group.slug)}) — capability `{_safe(group.capability)}`",
            "",
        ]
        if not rules:
            lines += ["(no rules)", ""]
            continue
        for rule in listed:
            item = carried.get(rule.ruleId or "")
            from_run = plan.fromRunId if plan and item else None
            lines += [
                _item_block(
                    rule,
                    labels_for(
                        rule, catalog.coverage, from_run, selection.contradicted.get(rule.ruleId or "")
                    ),
                    answers.get(rule.ruleId or ""),
                    item,
                    from_run or "",
                ),
                "",
            ]
            if (rule.ruleId or "") in selection.calls:
                flagged_total += 1
        if clean:
            lines += [_bulk_block(group.slug, clean), ""]
    if flagged_total == 0:
        lines += ["No rule in this scope needs a call.", ""]
    lines += [
        "<!-- footer: answers apply only to this run's rule ids; a store never crosses runs -->",
        "",
    ]
    return "\n".join(lines), []


# ---------------------------------------------------------------------------
# packet items (the packet's questions as data, for a skill to ask one by one)


def _carried_data(item: CarryItem | None, plan: CarryPlan | None) -> dict[str, Any] | None:
    if item is None or plan is None:
        return None
    agreed, _note = prefill(item)
    return {
        "from": plan.fromRun,
        "fromRunId": plan.fromRunId,
        "agree": bool(agreed),
        "disposition": agreed or None,
        "sources": [
            {
                "key": source.key,
                "name": source.name,
                "disposition": source.disposition,
                "note": source.note,
                "judgment": source.judgment,
                "citation": source.citation,
                "overlap": source.overlap,
            }
            for source in item.sources
        ],
    }


def _evidence_by_key(rows: list[Any]) -> dict[str, dict[str, Any]]:
    """Each rule's current legacy evidence, by kind; rules with none are left out."""
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not row.results and not row.stale:
            continue
        evidence: dict[str, Any] = {"act": row.act}
        for kind in ("legacy", "coverage", "mutation"):
            evidence[kind] = row.result(kind)
        evidence["reasons"] = {kind: record.reason for kind, record in row.results.items() if record.reason}
        evidence["stale"] = list(row.stale)
        out[row.key] = evidence
    return out


def packet_items(
    output_dir: Path, group_slug: str | None = None, plan: CarryPlan | None = None
) -> tuple[dict[str, Any] | None, list[Finding]]:
    """The items ``packet build`` would list on their own, as data, and the clean
    rules each group's bulk question covers. Same selection and refusals as
    ``build_packet``; reads only."""
    selection, findings = _select(output_dir, group_slug, plan)
    if selection is None:
        return None, findings
    evidence = _evidence_by_key(selection.evidence)
    catalog, plan = selection.catalog, selection.plan
    items: list[dict[str, Any]] = []
    clean: dict[str, list[str]] = {}
    for group, _rules, listed, rest in selection.groups:
        for rule in listed:
            key = rule.ruleId or ""
            item = selection.carried.get(key)
            from_run = plan.fromRunId if plan and item else None
            answer = selection.answers.get(key)
            items.append(
                {
                    "key": key,
                    "group": group.slug,
                    "name": rule.name,
                    "category": rule.category,
                    "priority": rule.priority,
                    "confidence": rule.confidence,
                    "source": rule.source,
                    "given": rule.given,
                    "when": rule.when,
                    "then": rule.then,
                    "labels": labels_for(rule, catalog.coverage, from_run, selection.contradicted.get(key)),
                    "needsCall": key in selection.calls,
                    "disposition": (
                        {"disposition": answer.disposition, "note": answer.note} if answer else None
                    ),
                    "carried": _carried_data(item, plan if item else None),
                    "evidence": evidence.get(key),
                }
            )
        clean[group.slug] = [rule.ruleId or "" for rule in rest]
    payload = {
        "output": str(output_dir),
        "system": catalog.system,
        "scope": group_slug or "all groups",
        "items": items,
        "clean": clean,
        "counts": {
            "items": len(items),
            "needCall": sum(1 for item in items if item["needsCall"]),
            "answered": sum(1 for item in items if item["disposition"]),
            "clean": sum(len(ids) for ids in clean.values()),
        },
    }
    return payload, []


# ---------------------------------------------------------------------------
# ingest


def _tampered(item_id: str, message: str) -> Finding:
    return error("E_PACKET_TAMPERED", f"item {item_id}: {message}", element=item_id)


def _item_bodies(text: str) -> tuple[list[tuple[str, str]], list[Finding]]:
    """Each readable item's (id, body), in packet order. An id is readable when it
    has exactly one begin and one end marker, in that order, and its body holds no
    other item's marker; every other id is E_PACKET_TAMPERED."""
    markers = [m for m in _MARKER_RE.finditer(text) if m.group("kind") == "item"]
    by_id: dict[str, list[re.Match[str]]] = {}
    for marker in markers:
        by_id.setdefault(marker.group("id"), []).append(marker)
    bodies: list[tuple[int, str, str]] = []
    findings: list[Finding] = []
    for item_id, found in by_id.items():
        sides = [marker.group("side") for marker in found]
        if sides != ["begin", "end"]:
            findings.append(
                _tampered(
                    item_id,
                    f"{sides.count('begin')} begin and {sides.count('end')} end marker(s) "
                    "(expected one of each, in that order)",
                )
            )
            continue
        begin, end = found
        if any(begin.end() <= marker.start() < end.start() for marker in markers):
            findings.append(_tampered(item_id, "holds another item's marker"))
            continue
        bodies.append((begin.start(), item_id, text[begin.end() : end.start()]))
    return [(item_id, body) for _start, item_id, body in sorted(bodies)], findings


def _read_item(item_id: str, body: str) -> tuple[str | None, str, list[Finding]]:
    """(the one ticked box or None, the note verbatim, findings) — boxes are read
    outside the notes span only, against the item kind's own vocabulary."""
    notes = [m for m in _MARKER_RE.finditer(body) if m.group("kind") == "notes"]
    if [(m.group("id"), m.group("side")) for m in notes] != [(item_id, "begin"), (item_id, "end")]:
        return None, "", [_tampered(item_id, "its notes markers are missing, duplicated, or foreign")]
    begin, end = notes
    note = body[begin.end() : end.start()].strip("\n")  # verbatim: only the wrapping newlines go
    outside = body[: begin.start()] + "\n" + body[end.end() :]
    vocabulary = _BULK_OPTIONS if item_id.startswith(_BULK_PREFIX) else _OPTIONS
    findings: list[Finding] = []
    checked: list[str] = []
    for box in _BOX_RE.finditer(outside):
        tick, label = box.group(1), box.group(2)
        if tick.lower() != "x":
            continue
        if label not in vocabulary:
            findings.append(
                error(
                    "E_PACKET_VOCAB", f"item {item_id}: '{label}' is not in the vocabulary", element=item_id
                )
            )
            continue
        checked.append(label)
    if not findings and len(checked) > 1:
        findings.append(
            error(
                "E_PACKET_ANSWER",
                f"item {item_id}: {len(checked)} boxes checked (tick exactly one)",
                element=item_id,
            )
        )
    return (checked[0] if checked and not findings else None), note, findings


def parse_packet(text: str, known_ids: set[str]) -> tuple[list[DispositionEntry], list[Finding]]:
    """Parse an answered packet; trust only what markers delimit. An item with any
    finding records nothing; the other items still record their answers."""
    entries: list[DispositionEntry] = []
    text = text.replace("\r\n", "\n").replace("\r", "\n")  # a packet saved on Windows reads the same
    if _HEADER_BEGIN not in text or _HEADER_END not in text:
        return [], [error("E_PACKET_TAMPERED", "the packet header markers are missing")]

    packet_sha = sha256_text(text)
    bodies, findings = _item_bodies(text)
    if not bodies:
        findings.append(
            error("E_PACKET_TAMPERED", "the packet holds its header but no item that can be read")
        )
    for item_id, body in bodies:
        answer, note, item_findings = _read_item(item_id, body)
        findings += item_findings
        if answer is None:
            continue  # undecided items are not findings

        if item_id.startswith(_BULK_PREFIX):
            bulk = list(_BULK_RE.finditer(body))
            if len(bulk) != 1:
                findings.append(_tampered(item_id, "its bulk ids marker is missing or duplicated"))
                continue
            ids = [chunk for chunk in bulk[0].group("ids").split() if chunk]
            unknown = [rid for rid in ids if rid not in known_ids]
            for rid in unknown:
                findings.append(
                    error(
                        "E_PACKET_UNKNOWN",
                        f"bulk names rule {rid}, which the catalog does not have",
                        element=rid,
                    )
                )
            if unknown:
                continue
            disposition = "keep" if answer == "keep all" else "not-sure"
            for rid in ids:
                entries.append(
                    DispositionEntry(
                        ruleId=rid, disposition=disposition, note=note, at=now_iso(), packet=packet_sha
                    )
                )
        else:
            if item_id not in known_ids:
                findings.append(
                    error("E_PACKET_UNKNOWN", f"rule {item_id} is not in this run's catalog", element=item_id)
                )
                continue
            if answer in ("change", "skip") and not note.strip():
                findings.append(
                    error(
                        "E_PACKET_NOTE_REQUIRED", f"rule {item_id}: {answer} requires a note", element=item_id
                    )
                )
                continue
            entries.append(
                DispositionEntry(
                    ruleId=item_id, disposition=answer, note=note, at=now_iso(), packet=packet_sha
                )
            )

    return entries, findings


# ---------------------------------------------------------------------------
# set: one disposition, one command


def known_keys(
    output_dir: Path, catalog: RuleCatalog, target: Path | None = None
) -> tuple[set[str] | None, list[Finding]]:
    """The keys an answer may name: the run's catalog ids and, for a handed-off run,
    every key of the target's port changes — so a hand-added `<change-id>/hN` key
    can carry its disposition too. None (with findings) when the target cannot be read."""
    from derive_spec_v2.models.handoff import is_handed_off
    from derive_spec_v2.reconcile import reconcile, resolve_pair

    known = {rule.ruleId or "" for rule in catalog.confirmed}
    if is_handed_off(output_dir):
        pair, findings = resolve_pair(target or output_dir)
        if pair is None:
            return None, findings
        try:
            known |= {key for change in reconcile(pair).changes for key in change.keys}
        except UnreadableStoreError as exc:
            return None, [exc.finding]
    return known, []


def set_disposition(
    output_dir: Path, key: str, disposition: str, note: str = "", *, target: Path | None = None
) -> tuple[DispositionEntry | None, list[Finding]]:
    """Validate one answer as ingest would and append it (provenance `set`); the key
    must be one of ``known_keys``."""
    from derive_spec_v2.models.disposition import VOCABULARY, append_entries

    try:
        catalog = load_catalog(output_dir)
    except (OSError, ValueError) as exc:
        return None, [error("E_CONFIG", f"no readable catalog: {exc}", where=str(output_dir))]
    if (partial := partial_finding(catalog, output_dir)) is not None:
        return None, [partial]
    try:
        load_store(output_dir)  # never append over a store that cannot be read (D15)
    except UnreadableStoreError as exc:
        return None, [exc.finding]
    known, findings = known_keys(output_dir, catalog, target)
    if known is None:
        return None, findings
    if key not in known:
        return None, [
            error("E_PACKET_UNKNOWN", f"{key} is not in this run's catalog or reconciled keys", element=key)
        ]
    if disposition not in VOCABULARY:
        return None, [
            error(
                "E_PACKET_VOCAB",
                f"'{disposition}' is not one of {', '.join(VOCABULARY)}",
                element=key,
            )
        ]
    if disposition in ("change", "skip") and not note.strip():
        return None, [error("E_PACKET_NOTE_REQUIRED", f"{key}: {disposition} requires --note", element=key)]
    entry = DispositionEntry(ruleId=key, disposition=disposition, note=note, at=now_iso(), provenance="set")
    append_entries(output_dir, [entry])
    return entry, []


def packet_status(output_dir: Path) -> tuple[dict[str, Any] | None, list[Finding]]:
    """Per group: calls needed / decided / open; plus stale store ids (answers for
    keys outside ``known_keys``)."""
    try:
        catalog = load_catalog(output_dir)
        groupings = GroupingsFile.model_validate_json(
            (output_dir / ANALYSIS_SUBDIR / GROUPINGS_FILENAME).read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as exc:
        return None, [error("E_CONFIG", f"packet needs a grouped run: {exc}", where=str(output_dir))]
    if (partial := partial_finding(catalog, output_dir)) is not None:
        return None, [partial]
    try:
        store = load_store(output_dir)
    except UnreadableStoreError as exc:
        return None, [exc.finding]
    answers = latest_answers(store)
    known, findings = known_keys(output_dir, catalog)
    if known is None:
        return None, findings
    by_id = {rule.ruleId: rule for rule in catalog.confirmed}
    carried = carried_ids(output_dir)
    contradicted, evidence_findings = contradicted_keys(output_dir)
    if evidence_findings:
        return None, evidence_findings
    groups: list[dict[str, Any]] = []
    for group in groupings.groups:
        flagged = [
            rid
            for rid in group.ruleIds
            if rid in by_id and needs_call(by_id[rid], catalog.coverage, carried, contradicted)
        ]
        decided = [rid for rid in flagged if rid in answers]
        groups.append(
            {
                "group": group.slug,
                "callsNeeded": len(flagged),
                "decided": len(decided),
                "open": len(flagged) - len(decided),
            }
        )
    return {
        "groups": groups,
        "stale": stale_ids(store, known),
        "totalCallsNeeded": sum(g["callsNeeded"] for g in groups),
        "totalDecided": sum(g["decided"] for g in groups),
        "carried": {
            "items": len(carried),
            "decided": len([rid for rid in carried if rid in answers]),
            "open": len([rid for rid in carried if rid not in answers]),
        },
    }, []


def attach_carried_from(output_dir: Path, entries: list[DispositionEntry]) -> list[DispositionEntry]:
    """Stamp ingested answers for carried rules with the prior run's keys — from
    the stored match table, never from packet text; kept or changed alike."""
    plan = load_carry(output_dir)
    if plan is None:
        return []
    by_rule = plan.by_rule()
    stamped = []
    for entry in entries:
        item = by_rule.get(entry.ruleId)
        if item is not None:
            entry.carriedFrom = CarriedFrom(run=plan.fromRunId, keys=[source.key for source in item.sources])
            stamped.append(entry)
    return stamped
