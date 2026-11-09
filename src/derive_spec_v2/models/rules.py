"""Pydantic models for Stage A: rule cards, verdicts, judgements, catalog.

The rule-card shape mirrors the code-modernization plugin's RULES_SCHEMA (see
NOTICE): the field names the runner prompts use are exactly these, so prompts
and schemas stay in lockstep via ``model_json_schema()``.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Category = Literal["Calculation", "Validation", "Lifecycle", "Policy"]
Priority = Literal["P0", "P1", "P2"]
Confidence = Literal["High", "Medium", "Low"]

# Citations: ``path:start-end`` or ``path:line``, repo-relative. The path is
# everything before the line range — spaces, parentheses, and commas included,
# as the sharder mines them — but never a control character (a citation must
# never carry a second prompt line) or a backtick (cards show it as code). It
# starts at neither whitespace nor a list separator. A range ends at
# whitespace, a backtick, a comma, a semicolon, or the end of the text, so a
# list of citations reads as several ranges. One definition for the rule
# validator, the renderer (``split_citation``), and reconcile's readers.
_CONTROL = r"\x00-\x1f\x7f"
_PATH_START = rf"[^\s`,;{_CONTROL}]"
_PATH_CHAR = rf"[^`{_CONTROL}]"
_RANGE = r":(?P<start>\d+)(?:-(?P<end>\d+))?"
_RANGE_END = r"(?:[\s`,;]|\Z)"
# One range inside text (a citation, a citation list, a note).
CITATION_RANGE_RE = re.compile(rf"(?P<path>{_PATH_START}{_PATH_CHAR}*?){_RANGE}(?={_RANGE_END})")
# ONE citation: the whole text is a single range, so its path is everything
# before the last ``:start[-end]`` and holds no earlier range that ends at a
# separator (``a.py:1-2; b.py:3`` is two citations, never one).
CITATION_RE = re.compile(rf"(?P<path>{_PATH_START}(?:(?!:\d+(?:-\d+)?{_RANGE_END}){_PATH_CHAR})*){_RANGE}\Z")


def citation_path(citation: str) -> str | None:
    """The path of ONE citation (everything before its line range), or None."""
    match = CITATION_RE.match(citation)
    return match.group("path") if match else None


def citation_range(citation: str) -> tuple[str, int, int] | None:
    """ONE validated citation (a rule's ``source``, an ``alsoCited`` entry) as
    (path, first line, last line) — its path whole, spaces and all — or None."""
    match = CITATION_RE.match(citation)
    if match is None:
        return None
    start = int(match.group("start"))
    end = int(match.group("end") or start)
    return match.group("path"), min(start, end), max(start, end)


# The document order categories appear in BUSINESS_RULES.md — the renderer and
# RULE-NNN assignment both follow it.
CATEGORIES = ["Calculation", "Validation", "Lifecycle", "Policy"]


def _text_or_join(value: object) -> object:
    """Models sometimes emit a list (or object) where the card format wants a
    text line — observed live with glm-5.2 returning ``parameters`` as an
    array. Coerce instead of rejecting: join lists, flatten objects."""
    if isinstance(value, list):
        return "; ".join(str(item) for item in value if str(item).strip())
    if isinstance(value, dict):
        return "; ".join(f"{key}: {item}" for key, item in value.items())
    return value


class RuleCard(BaseModel):
    """One business rule, in the shape the renderer and openspec mapping expect."""

    model_config = ConfigDict(populate_by_name=True)

    name: str
    category: Category
    priority: Priority
    source: str
    plainEnglish: str
    given: str
    when: str
    then: str
    confidence: Confidence
    and_: str | None = Field(default=None, alias="and")
    parameters: str | None = None
    edgeCases: list[str] = Field(default_factory=list)
    suspectedDefect: str | None = None
    smeQuestion: str | None = None
    # the function, method or class enclosing the cited lines; "" at module level or when
    # the extractor did not say (optional: an old reply shape needs no repair) (D11)
    anchor: str = ""
    # Assigned downstream (never by a runner):
    ruleId: str | None = None
    alsoCited: list[str] = Field(default_factory=list)

    @field_validator(
        "name",
        "plainEnglish",
        "given",
        "when",
        "then",
        "and_",
        "parameters",
        "suspectedDefect",
        "smeQuestion",
        mode="before",
    )
    @classmethod
    def _coerce_text_fields(cls, value: object) -> object:
        return _text_or_join(value)

    @field_validator("anchor", mode="before")
    @classmethod
    def _coerce_anchor(cls, value: object) -> object:
        if value is None:
            return ""
        text = _text_or_join(value)
        return " ".join(str(text).split()) if isinstance(text, str) else text

    @field_validator("edgeCases", mode="before")
    @classmethod
    def _coerce_edge_cases(cls, value: object) -> object:
        if isinstance(value, str):
            return [value]
        return value

    @model_validator(mode="before")
    @classmethod
    def _split_multi_citation_source(cls, data: object) -> object:
        """A `source` holding several citations becomes the first as `source` with the
        rest appended to `alsoCited` — recorded on the card, no repair spent (D6). A
        string with no citation in it still fails the one-citation check below."""
        if not isinstance(data, dict) or not isinstance(data.get("source"), str):
            return data
        source = data["source"].strip()
        if CITATION_RE.match(source):
            return data
        found = [m.group(0) for m in CITATION_RANGE_RE.finditer(source)]
        if len(found) < 2:
            return data
        also = data.get("alsoCited")
        also = list(also) if isinstance(also, list) else []
        extras = [c for c in found[1:] if c != found[0] and c not in also]
        return {**data, "source": found[0], "alsoCited": [*also, *extras]}

    @field_validator("source")
    @classmethod
    def _source_is_one_citation(cls, value: str) -> str:
        if not CITATION_RE.match(value.strip()):
            raise ValueError(f"source must be one 'path:start-end' citation, got: {value!r}")
        return value.strip()

    @model_validator(mode="after")
    def _sme_question_below_high(self) -> RuleCard:
        """Below-High confidence needs an SME question; a card without one gets a
        synthesized question naming the rule and its citation instead of a repair (D6)."""
        if self.confidence != "High" and not (self.smeQuestion or "").strip():
            self.smeQuestion = (
                f"Confirm '{self.name}' as described; the extractor was not confident about "
                f"the behavior at {self.source}."
            )
        return self


class ExtractorResult(BaseModel):
    """One extractor call's reply: rule cards plus what it saw.

    Every result shape REQUIRES its main field (D5): a wrapped reply, a key typo,
    or a CLI event object then fails validation and gets a repair instead of
    validating as an empty result. Unknown top-level keys stay ignored."""

    rules: list[RuleCard]
    coveredAreas: list[str] = Field(default_factory=list)
    injectionSuspects: list[str] = Field(default_factory=list)


class RefereeVerdict(BaseModel):
    """One rule's citation verdict: confirmed / refuted / wrong-citation."""

    ruleRef: str  # "source | name" — matches the fenced spec the referee got
    verdict: Literal["confirmed", "refuted", "wrong-citation"]
    reason: str
    correctedSource: str | None = None
    correctedAnchor: str | None = None  # replaces the card's anchor on a confirmed or re-cited rule (D11)
    injectionSuspected: str | None = None

    @field_validator("reason", "correctedSource", "correctedAnchor", "injectionSuspected", mode="before")
    @classmethod
    def _coerce_text(cls, value: object) -> object:
        return _text_or_join(value)


class RefereeBatch(BaseModel):
    verdicts: list[RefereeVerdict]


class P0Judgement(BaseModel):
    """The fidelity judge's view of one P0 rule: re-derived from the cited lines."""

    p0Justified: bool
    faithful: bool
    reason: str

    @field_validator("reason", mode="before")
    @classmethod
    def _coerce_text(cls, value: object) -> object:
        return _text_or_join(value)


class DataObjectField(BaseModel):
    name: str
    type: str
    note: str | None = None


class DataObject(BaseModel):
    name: str
    source: str
    fields: list[DataObjectField] = Field(default_factory=list)
    consumedBy: list[str] = Field(default_factory=list)


class DataObjectsResult(BaseModel):
    dataObjects: list[DataObject]


class ComplianceVerdict(BaseModel):
    """The compliance judge's view of one P0 card, from the batched call (D1, D2): whether
    breaking it would raise a compliance/audit/financial-control concern. No fidelity vote —
    the judge reads no code; an extra `faithful` key in a reply is ignored."""

    ruleRef: str  # "source | name" — matches the fenced card the judge got
    p0Justified: bool
    reason: str

    @field_validator("reason", mode="before")
    @classmethod
    def _coerce_reason(cls, value: object) -> object:
        return _text_or_join(value)


class ComplianceVerdicts(BaseModel):
    verdicts: list[ComplianceVerdict]


class ConsolidateGroup(BaseModel):
    """Indices refer to the numbered list the consolidation prompt was given."""

    keep: int
    merge: list[int] = Field(default_factory=list)


class ConsolidateGroups(BaseModel):
    groups: list[ConsolidateGroup]


class FoldedRule(BaseModel):
    name: str
    source: str
    into: str


class RejectedRule(BaseModel):
    rule: dict[str, Any]
    rejectionReason: str


class UnverifiedRule(BaseModel):
    rule: dict[str, Any]
    unverifiedReason: str


class CoverageGaps(BaseModel):
    skippedModules: list[str] = Field(default_factory=list)
    failedModules: list[str] = Field(default_factory=list)
    droppedModules: list[str] = Field(default_factory=list)
    skippedPhases: list[str] = Field(default_factory=list)
    rerunModules: list[dict[str, Any]] = Field(default_factory=list)
    p0Unjudged: list[str] = Field(default_factory=list)


class CatalogStats(BaseModel):
    confirmed: int = 0
    rejected: int = 0
    unverified: int = 0
    p0: int = 0
    needsSme: int = 0
    folded: int = 0
    injectionFlags: int = 0
    calls: int = 0
    costUsd: float | None = None


Phase = Literal["mining", "refereeing", "consolidating", "p0-panel", "data-objects", "done"]


class ExtractProgress(BaseModel):
    """The live-progress block a checkpoint carries (and the final catalog keeps,
    with phase ``done``): where the stage is, how much it has seen, what it mined."""

    phase: Phase = "mining"
    round: int = 0
    shardsDone: int = 0
    shardsTotal: int = 0
    candidates: int = 0  # deduped sightings absorbed so far
    confirmed: int = 0
    rejected: int = 0
    unverified: int = 0
    p0Judged: int = 0
    p0Total: int = 0
    minedFiles: list[str] = Field(default_factory=list)  # repo-relative files an extractor covered
    calls: int = 0
    costUsd: float | None = None
    updatedAt: str = ""


class RuleCatalog(BaseModel):
    """``analysis/rules_result.json`` — Stage A's whole output.

    While the stage runs the file is a CHECKPOINT: ``partial`` is true, no rule
    carries a ``ruleId`` (ids are assigned once, at completion), ``pending`` lists
    the candidates still awaiting their referee, and ``progress`` says where the
    stage is. Every pre-checkpoint catalog validates as complete (defaults).
    """

    system: str
    mode: Literal["modules", "lenses"]
    rounds: int = 1
    confirmed: list[RuleCard] = Field(default_factory=list)
    folded: list[FoldedRule] = Field(default_factory=list)
    rejected: list[RejectedRule] = Field(default_factory=list)
    unverified: list[UnverifiedRule] = Field(default_factory=list)
    dataObjects: list[DataObject] = Field(default_factory=list)
    injectionFlags: list[str] = Field(default_factory=list)
    coverage: CoverageGaps = Field(default_factory=CoverageGaps)
    stats: CatalogStats = Field(default_factory=CatalogStats)
    partial: bool = False
    progress: ExtractProgress | None = None
    pending: list[RuleCard] = Field(default_factory=list)  # checkpoints only: awaiting a referee


def folded_still_confirmed(catalog: RuleCatalog) -> list[str]:
    """The confirmed rules a catalog ALSO lists as folded: a confirmed rule whose
    ``name`` and ``source`` equal a folded entry's (D2). Catalogs built before
    consolidation removed merged rules keep every folded duplicate confirmed,
    with an id of its own; they are flagged (``W_CATALOG_FOLDED_CONFIRMED``,
    from ``ds2 status`` and tracker health), never renumbered. Returns the ids
    in catalog order (a checkpoint's id-less rule by its name)."""
    folded = {(entry.name, entry.source) for entry in catalog.folded}
    return [rule.ruleId or rule.name for rule in catalog.confirmed if (rule.name, rule.source) in folded]
