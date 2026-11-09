"""The rule catalog — Stage A's in-memory state machine.

Ports the code-modernization workflow's catalog semantics (see NOTICE): dedupe
before verification with refuted keys never resurfacing; per-rule verdict
folding; conservative consolidation; the two-judge P0 panel; deterministic
RULE-NNN assignment in renderer order.
"""

from __future__ import annotations

from derive_spec_v2.models.rules import (
    CATEGORIES,
    CITATION_RE,
    CatalogStats,
    ComplianceVerdict,
    ConsolidateGroup,
    CoverageGaps,
    DataObject,
    ExtractProgress,
    FoldedRule,
    P0Judgement,
    RefereeVerdict,
    RejectedRule,
    RuleCard,
    RuleCatalog,
    UnverifiedRule,
    citation_path,
)
from derive_spec_v2.textio import normalize_ws

PRIORITY_RANK = {"P0": 0, "P1": 1, "P2": 2}
CONFIDENCE_RANK = {"High": 0, "Medium": 1, "Low": 2}


def rule_ref(rule: RuleCard) -> str:
    """The identity a verdict echoes back: ``source | name``."""
    return f"{rule.source} | {rule.name}"


def renderer_sort_key(rule: RuleCard) -> tuple[int, int, str]:
    """The order rules appear in BUSINESS_RULES.md (category, priority, source) —
    RULE-NNN ids are assigned in this order, so the renderer and the ids can
    never disagree."""
    category = CATEGORIES.index(rule.category) if rule.category in CATEGORIES else len(CATEGORIES)
    return (category, PRIORITY_RANK.get(rule.priority, 1), str(rule.source))


class Catalog:
    """One run's rules: confirmed, folded, rejected, unverified, gaps."""

    def __init__(self, system: str, mode: str) -> None:
        self.system = system
        self.mode = mode
        self.confirmed: list[RuleCard] = []
        self.folded: list[FoldedRule] = []
        self.rejected: list[RejectedRule] = []
        self.unverified: list[UnverifiedRule] = []
        self.dataObjects: list[DataObject] = []
        self.injectionFlags: list[str] = []
        self.coverage = CoverageGaps()
        self.rounds = 0
        self.calls = 0
        self.candidates = 0  # deduped sightings absorbed so far (checkpoint counter)
        self.pending: list[RuleCard] = []  # absorbed, awaiting their referee
        self._seen: set[tuple[str, str]] = set()

    # -- dedupe -----------------------------------------------------------

    @staticmethod
    def dedupe_key(rule: RuleCard, source: str | None = None) -> tuple[str, str]:
        citation = source or rule.source
        source_file = citation_path(citation) or citation.split(":")[0]
        return (source_file, normalize_ws(rule.name))

    def absorb(self, rules: list[RuleCard], injection_suspects: list[str] | None = None) -> list[RuleCard]:
        """Take an extractor's rules; return the fresh ones. Dedupe happens
        BEFORE verification, so a refuted key can never resurface."""
        if injection_suspects:
            for suspect in injection_suspects:
                if suspect not in self.injectionFlags:
                    self.injectionFlags.append(suspect)
        fresh: list[RuleCard] = []
        for rule in rules:
            key = self.dedupe_key(rule)
            if key in self._seen:
                continue
            self._seen.add(key)
            fresh.append(rule)
        self.candidates += len(fresh)
        self.pending.extend(fresh)
        return fresh

    def drop_pending(self, rules: list[RuleCard]) -> None:
        """These candidates have met their fate (verdict, or no budget for one)."""
        gone = {id(rule) for rule in rules}
        self.pending = [rule for rule in self.pending if id(rule) not in gone]

    # -- verdicts ---------------------------------------------------------

    def fold_verdicts(self, rules: list[RuleCard], verdicts: list[RefereeVerdict]) -> None:
        by_ref = {v.ruleRef: v for v in verdicts}
        for rule in rules:
            verdict = by_ref.get(rule_ref(rule))
            self._apply_verdict(rule, verdict)
        self.drop_pending(rules)

    @staticmethod
    def _correct_anchor(rule: RuleCard, verdict: RefereeVerdict) -> None:
        corrected = " ".join((verdict.correctedAnchor or "").split())
        if corrected:
            rule.anchor = corrected

    def _apply_verdict(self, rule: RuleCard, verdict: RefereeVerdict | None) -> None:
        dumped = rule.model_dump(mode="json", by_alias=True)
        if verdict is None:
            self.unverified.append(UnverifiedRule(rule=dumped, unverifiedReason="no verdict was returned"))
            return
        if verdict.verdict == "confirmed":
            self._correct_anchor(rule, verdict)
            self.confirmed.append(rule)
            return
        if verdict.verdict == "refuted":
            reason = verdict.reason or "the citation does not implement the rule"
            self.rejected.append(RejectedRule(rule=dumped, rejectionReason=reason))
            return
        # wrong-citation: re-cite at the corrected location, or fold as duplicate.
        # The rule's own key is always in _seen (absorb added it), so only a
        # DIFFERENT sighting at the corrected location counts as a duplicate.
        corrected = (verdict.correctedSource or "").strip()
        if not corrected or not CITATION_RE.match(corrected):
            self.unverified.append(
                UnverifiedRule(rule=dumped, unverifiedReason="wrong citation without a usable correction")
            )
            return
        own_key = self.dedupe_key(rule)
        corrected_key = self.dedupe_key(rule, source=corrected)
        if corrected_key in self._seen and corrected_key != own_key:
            self.folded.append(FoldedRule(name=rule.name, source=rule.source, into=rule.name))
            return
        self._seen.add(corrected_key)
        rule.source = corrected
        self._correct_anchor(rule, verdict)
        rule.confidence = "Medium"
        if not rule.smeQuestion:
            rule.smeQuestion = f"Re-cited after a wrong citation; confirm the behavior at {corrected}."
        elif verdict.reason:
            rule.smeQuestion = f"{rule.smeQuestion} (referee: {verdict.reason})"
        self.confirmed.append(rule)

    # -- consolidation ----------------------------------------------------

    def apply_consolidation(self, chunk: list[RuleCard], groups: list[ConsolidateGroup]) -> int:
        """Merge duplicates describing the SAME behavior in different places.
        Kept rule absorbs citations, highest priority, lowest confidence, and
        every defect/SME question of the group. Out-of-range groups are skipped
        whole. A merged rule leaves ``confirmed`` (by identity), so the P0 panel,
        data objects, ids, and rendering never see it (D2). Returns how many
        rules were folded."""
        folded_count = 0
        merged_ids: set[int] = set()
        merged: list[RuleCard] = []
        for group in groups:
            keep_index = group.keep - 1  # prompts number from 1
            merge_indexes = [m - 1 for m in group.merge]
            valid = (
                0 <= keep_index < len(chunk)
                and all(0 <= i < len(chunk) for i in merge_indexes)
                and keep_index not in merge_indexes
                and not (merged_ids & set(merge_indexes))
                and keep_index not in merged_ids
            )
            if not valid:
                continue
            keep = chunk[keep_index]
            for index in merge_indexes:
                duplicate = chunk[index]
                merged_ids.add(index)
                if duplicate.source not in keep.alsoCited:
                    keep.alsoCited.append(duplicate.source)
                if PRIORITY_RANK[duplicate.priority] < PRIORITY_RANK[keep.priority]:
                    keep.priority = duplicate.priority
                if CONFIDENCE_RANK[duplicate.confidence] > CONFIDENCE_RANK[keep.confidence]:
                    keep.confidence = duplicate.confidence
                if duplicate.suspectedDefect and duplicate.suspectedDefect != keep.suspectedDefect:
                    keep.suspectedDefect = (
                        f"{keep.suspectedDefect}; also {duplicate.suspectedDefect}"
                        if keep.suspectedDefect
                        else duplicate.suspectedDefect
                    )
                if duplicate.smeQuestion and duplicate.smeQuestion != keep.smeQuestion:
                    keep.smeQuestion = (
                        f"{keep.smeQuestion} Also: {duplicate.smeQuestion}"
                        if keep.smeQuestion
                        else duplicate.smeQuestion
                    )
                self.folded.append(FoldedRule(name=duplicate.name, source=duplicate.source, into=keep.name))
                merged.append(duplicate)
                folded_count += 1
            merged_ids.add(keep_index)
        gone = {id(rule) for rule in merged}  # identity: an equal rule elsewhere stays
        self.confirmed = [rule for rule in self.confirmed if id(rule) not in gone]
        return folded_count

    # -- P0 panel ---------------------------------------------------------

    def apply_p0_panel(
        self,
        rule: RuleCard,
        compliance: ComplianceVerdict | None,
        fidelity: P0Judgement | None,
    ) -> None:
        """The panel rules, applied per rule (trim-redundant-extraction-checks D1–D3):

        - compliance missing → keep P0 (never silently demote), confidence at most
          Medium, SME question, recorded in coverage.p0Unjudged
        - compliance does not justify P0 → demote to P1 + SME question; no fidelity
          read was spent and the confidence stands (a P1 rule never had one)
        - compliance justifies, fidelity missing → keep P0, confidence at most Medium,
          SME question, p0Unjudged
        - fidelity does not justify → demote to P1 + SME question
        - fidelity finds the card unfaithful → confidence Medium + SME question
        """
        if compliance is None:
            self._unjudged(rule)
            return
        if not compliance.p0Justified:
            rule.priority = "P1"
            rule.smeQuestion = (
                f"P0 demoted by the panel: {compliance.reason}. Confirm the priority with an SME."
            )
            return
        if fidelity is None:
            self._unjudged(rule)
            return
        if not fidelity.p0Justified:
            rule.priority = "P1"
            rule.smeQuestion = (
                f"P0 demoted by the panel: {fidelity.reason}. Confirm the priority with an SME."
            )
        if not fidelity.faithful:
            rule.confidence = self._worst_confidence(rule.confidence, "Medium")
            extra = f"Panel questioned fidelity: {fidelity.reason}."
            rule.smeQuestion = f"{rule.smeQuestion} {extra}".strip() if rule.smeQuestion else extra

    def _unjudged(self, rule: RuleCard) -> None:
        rule.confidence = self._worst_confidence(rule.confidence, "Medium")
        if not rule.smeQuestion:
            rule.smeQuestion = (
                "The P0 panel did not judge this rule (budget or failure); "
                "confirm its priority with someone who knows the system."
            )
        self.coverage.p0Unjudged.append(rule.name)

    @staticmethod
    def _worst_confidence(current: str, floor: str) -> str:
        if CONFIDENCE_RANK[current] > CONFIDENCE_RANK[floor]:
            return current
        return floor

    # -- ids and the final catalog -----------------------------------------

    def assign_rule_ids(self) -> None:
        """RULE-NNN in renderer order — stable across runs of the same catalog."""
        self.confirmed.sort(key=renderer_sort_key)
        for number, rule in enumerate(self.confirmed, start=1):
            rule.ruleId = f"RULE-{number:03d}"

    def to_checkpoint(self, progress: ExtractProgress) -> RuleCatalog:
        """The partial catalog a mid-run reader gets: copies of the confirmed
        rules WITHOUT ids (ids exist only at completion), the pending candidates,
        the progress block — and the live catalog itself untouched."""
        return RuleCatalog(
            system=self.system,
            mode=self.mode,
            rounds=self.rounds,
            confirmed=[rule.model_copy(update={"ruleId": None}) for rule in self.confirmed],
            folded=list(self.folded),
            rejected=list(self.rejected),
            unverified=list(self.unverified),
            dataObjects=list(self.dataObjects),
            injectionFlags=list(self.injectionFlags),
            coverage=self.coverage.model_copy(deep=True),
            stats=CatalogStats(
                confirmed=len(self.confirmed),
                rejected=len(self.rejected),
                unverified=len(self.unverified),
                p0=sum(1 for r in self.confirmed if r.priority == "P0"),
                needsSme=sum(1 for r in self.confirmed if r.confidence != "High"),
                folded=len(self.folded),
                injectionFlags=len(self.injectionFlags),
                calls=progress.calls,
                costUsd=progress.costUsd,
            ),
            partial=True,
            progress=progress,
            pending=[rule.model_copy(update={"ruleId": None}) for rule in self.pending],
        )

    def to_catalog(self) -> RuleCatalog:
        self.assign_rule_ids()
        stats = {
            "confirmed": len(self.confirmed),
            "rejected": len(self.rejected),
            "unverified": len(self.unverified),
            "p0": sum(1 for r in self.confirmed if r.priority == "P0"),
            "needsSme": sum(1 for r in self.confirmed if r.confidence != "High"),
            "folded": len(self.folded),
            "injectionFlags": len(self.injectionFlags),
            "calls": self.calls,
        }
        return RuleCatalog(
            system=self.system,
            mode=self.mode,
            rounds=self.rounds,
            confirmed=self.confirmed,
            folded=self.folded,
            rejected=self.rejected,
            unverified=self.unverified,
            dataObjects=self.dataObjects,
            injectionFlags=self.injectionFlags,
            coverage=self.coverage,
            stats={k: v for k, v in stats.items()},  # type: ignore[arg-type]
        )
