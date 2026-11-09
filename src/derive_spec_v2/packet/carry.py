"""Carrying a prior run's answers to a new run of the same legacy code.

Zero runner calls. Rule ids are positions in one catalog and names are never
reproduced by a second extraction, so identity is the citation: two rules match
when they cite the same file and their line ranges overlap by at least half of
the lines they span together. The carry is recorded in the new run's
``carry.json`` and offered back in its packet; nothing counts until a person
ingests it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from derive_spec_v2.extract.pipeline import ANALYSIS_SUBDIR
from derive_spec_v2.findings import Finding, error, warning
from derive_spec_v2.group import GROUPINGS_FILENAME, load_catalog, partial_finding
from derive_spec_v2.models.carry import (
    MATCH_THRESHOLD,
    CarriedSource,
    CarryItem,
    CarryPlan,
    UnmatchedAnswer,
)
from derive_spec_v2.models.disposition import UnreadableStoreError, latest_answers, load_store
from derive_spec_v2.models.grouping import GroupingsFile
from derive_spec_v2.models.handoff import is_handed_off
from derive_spec_v2.models.rules import RuleCard, RuleCatalog, citation_range
from derive_spec_v2.models.state import RunStateDoc
from derive_spec_v2.reconcile import citation_ranges, reconcile, resolve_pair
from derive_spec_v2.state import STATE_DIRNAME, STATE_FILENAME

Range = tuple[str, int, int]


def rule_ranges(rule: RuleCard) -> list[Range]:
    """A rule's citation and the citations of its other sightings: each one
    validated citation, its path whole (free text only if it is not one)."""
    ranges: list[Range] = []
    for citation in (rule.source, *rule.alsoCited):
        one = citation_range(citation)
        ranges += [(Path(one[0]).as_posix(), one[1], one[2])] if one else citation_ranges(citation)
    return ranges


def overlap(first: list[Range], second: list[Range]) -> float:
    """Best Jaccard overlap of same-file line ranges: shared lines over the
    lines the two ranges span together; 0.0 when no file is shared."""
    best = 0.0
    for path_a, start_a, end_a in first:
        for path_b, start_b, end_b in second:
            if path_a != path_b:
                continue
            shared = min(end_a, end_b) - max(start_a, start_b) + 1
            if shared <= 0:
                continue
            spanned = max(end_a, end_b) - min(start_a, start_b) + 1
            best = max(best, shared / spanned)
    return best


# ---------------------------------------------------------------------------
# building the carry


@dataclass
class _Source:
    """A prior-run key with something to carry: an answer, a judgment, or both."""

    key: str
    ranges: list[Range]
    name: str = ""
    given: str = ""
    when: str = ""
    then: str = ""
    citation: str = ""
    disposition: str | None = None
    note: str = ""
    judgment: str | None = None


def _load(run: Path, label: str) -> tuple[RunStateDoc | None, RuleCatalog | None, list[Finding]]:
    try:
        state = RunStateDoc.model_validate_json(
            (run / STATE_DIRNAME / STATE_FILENAME).read_text(encoding="utf-8")
        )
        catalog = load_catalog(run)
    except (OSError, ValueError) as exc:
        return None, None, [error("E_CONFIG", f"{label} is not a completed run: {exc}", where=str(run))]
    if (partial := partial_finding(catalog, run)) is not None:
        return None, None, [partial]
    return state, catalog, []


def _judged_sources(prior: Path, catalog: RuleCatalog, findings: list[Finding]) -> dict[str, _Source]:
    """What the prior run's operator did in its target, as carriable sources:
    refuted / corrected / evidence-only derived keys (located by the prior
    catalog's citation) and hand-added keys (located by their entry's citation).
    Judged across the target (``Reconciliation.judged``): a moved key is neither."""
    sources: dict[str, _Source] = {}
    if not is_handed_off(prior):
        return sources
    pair, pair_findings = resolve_pair(prior)
    if pair is None:
        code = pair_findings[0].code if pair_findings else "?"
        findings.append(
            warning(
                "W_CARRY_TARGET_UNREAD",
                f"the prior run's handoff target could not be read ({code}); its refutations, "
                "corrections, and hand-added rules are not carried — its answers are",
                where=str(prior),
            )
        )
        return sources
    by_id = {rule.ruleId: rule for rule in catalog.confirmed}
    legacy_root = Path(pair.state.source).expanduser()  # where hand entries' citations resolve
    for _change, key, result, judgment in reconcile(pair).judged():
        if judgment in ("refuted", "correction", "evidence-only") and key in by_id:
            rule = by_id[key]
            sources[key] = _Source(
                key=key,
                ranges=rule_ranges(rule),
                name=rule.name,
                given=rule.given,
                when=rule.when,
                then=rule.then,
                citation=rule.source,
                judgment=judgment,
            )
        elif judgment == "added" and result.entry is not None:
            entry = result.entry
            sources[key] = _Source(
                key=key,
                ranges=citation_ranges(entry.citation, legacy_root),
                name=entry.name,
                given=entry.given,
                when=entry.when,
                then=entry.then,
                citation=entry.citation.strip("`"),
                judgment="added",
            )
    return sources


def build_carry(prior: Path, run: Path) -> tuple[CarryPlan | None, list[Finding]]:
    """Match the prior run's answers and judgments to ``run``'s rules by citation.

    Refuses (None) when either run is not complete or the two read different
    code. Reads only: nothing is written here (see ``write_carry``)."""
    prior_state, prior_catalog, findings = _load(prior, "the prior run")
    if prior_state is None or prior_catalog is None:
        return None, findings
    state, catalog, findings = _load(run, "the run")
    if state is None or catalog is None:
        return None, findings
    before = prior_state.sourceSnapshot.manifestSha
    after = state.sourceSnapshot.manifestSha
    # either recorded fingerprint may match: one run may predate the sorted walk (D29)
    if not before or not prior_state.sourceSnapshot.same_source(state.sourceSnapshot):
        return None, [
            error(
                "E_CARRY_SOURCE_CHANGED",
                f"the runs read different legacy code (source fingerprint {before[:12] or 'unknown'}… "
                f"vs {after[:12] or 'unknown'}…); answers carry only between runs of the same code",
                where=str(run),
            )
        ]

    try:
        prior_answers = latest_answers(load_store(prior))  # unknown answers carry nothing (D15)
    except UnreadableStoreError as exc:
        return None, [exc.finding]
    findings = []
    sources = _judged_sources(prior, prior_catalog, findings)
    by_id = {rule.ruleId: rule for rule in prior_catalog.confirmed}
    for key, answer in prior_answers.items():
        source = sources.get(key)
        if source is None:
            rule = by_id.get(key)
            source = _Source(key=key, ranges=rule_ranges(rule) if rule else [])
            if rule is not None:
                source.name, source.given, source.when, source.then = (
                    rule.name,
                    rule.given,
                    rule.when,
                    rule.then,
                )
                source.citation = rule.source
            sources[key] = source
        source.disposition, source.note = answer.disposition, answer.note

    targets = [(rule.ruleId or "", rule_ranges(rule)) for rule in catalog.confirmed]
    items: dict[str, list[CarriedSource]] = {}
    unmatched: list[UnmatchedAnswer] = []
    for key in sorted(sources):
        source = sources[key]
        scored = [(overlap(source.ranges, ranges), rule_id) for rule_id, ranges in targets]
        matched = [(score, rule_id) for score, rule_id in scored if score >= MATCH_THRESHOLD]
        for score, rule_id in matched:
            items.setdefault(rule_id, []).append(
                CarriedSource(
                    key=key,
                    overlap=round(score, 4),
                    name=source.name,
                    given=source.given,
                    when=source.when,
                    then=source.then,
                    citation=source.citation,
                    disposition=source.disposition,
                    note=source.note,
                    judgment=source.judgment,
                )
            )
        if not matched and source.disposition:
            nearest_score, nearest = max(scored, default=(0.0, None))
            entry = UnmatchedAnswer(key=key, disposition=source.disposition, note=source.note)
            near = ""
            if nearest is not None and nearest_score > 0:
                entry.nearest, entry.nearestOverlap = nearest, round(nearest_score, 4)
                near = f"; nearest is {nearest} (overlap {nearest_score:.2f}, below {MATCH_THRESHOLD})"
            unmatched.append(entry)
            findings.append(
                warning(
                    "W_CARRY_UNMATCHED",
                    f"the prior run's {source.disposition} answer for {key} matched no rule of this "
                    f"run{near}",
                    element=key,
                )
            )
    plan = CarryPlan(
        fromRun=str(prior.resolve()),
        fromRunId=prior_state.runId,
        fingerprint=after,
        threshold=MATCH_THRESHOLD,
        at=datetime.now(UTC).isoformat(timespec="seconds"),
        items=[CarryItem(ruleId=rule_id, sources=items[rule_id]) for rule_id in sorted(items)],
        unmatched=unmatched,
    )
    return plan, findings


# ---------------------------------------------------------------------------
# answers that arrive after the drafts


def after_propose_findings(run: Path, rule_ids: set[str]) -> list[Finding]:
    """``W_CARRY_AFTER_PROPOSE`` per group whose change was drafted before these
    rules' carried answers: propose reads answers only while it drafts."""
    if not rule_ids:
        return []
    try:
        state = RunStateDoc.model_validate_json(
            (run / STATE_DIRNAME / STATE_FILENAME).read_text(encoding="utf-8")
        )
        groupings = GroupingsFile.model_validate_json(
            (run / ANALYSIS_SUBDIR / GROUPINGS_FILENAME).read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        return []
    drafted = {change.slug for change in state.propose.changes}
    frozen = is_handed_off(run)
    findings: list[Finding] = []
    for group in groupings.groups:
        hit = sorted(set(group.ruleIds) & rule_ids)
        if not hit or group.slug not in drafted:
            continue
        rules = ", ".join(hit[:6]) + (" …" if len(hit) > 6 else "")
        if frozen:
            message = (
                f"{group.slug}: its change was drafted before the carried answers for {rules}, and the run "
                "was handed off, so the change is frozen; the answers still back parity and the tracker"
            )
        else:
            message = (
                f"{group.slug}: its change was drafted before the carried answers for {rules}; "
                f"re-draft it to apply them: ds2 propose {run} --only {group.slug} --redraft"
            )
        findings.append(warning("W_CARRY_AFTER_PROPOSE", message, element=group.slug))
    return findings
