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

# One citation per rule: ``path:start-end`` or ``path:line``, repo-relative.
CITATION_RE = re.compile(r"^[^\s`:,;()]+:\d+(-\d+)?$")

# The document order categories appear in BUSINESS_RULES.md — the renderer and
# RULE-NNN assignment both follow it.
CATEGORIES = ["Calculation", "Validation", "Lifecycle", "Policy"]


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
    # Assigned downstream (never by a runner):
    ruleId: str | None = None
    alsoCited: list[str] = Field(default_factory=list)

    @field_validator("source")
    @classmethod
    def _source_is_one_citation(cls, value: str) -> str:
        if not CITATION_RE.match(value.strip()):
            raise ValueError(f"source must be one 'path:start-end' citation, got: {value!r}")
        return value.strip()

    @model_validator(mode="after")
    def _sme_question_below_high(self) -> RuleCard:
        if self.confidence != "High" and not (self.smeQuestion or "").strip():
            raise ValueError("smeQuestion is required whenever confidence is below High")
        return self


class ExtractorResult(BaseModel):
    """One extractor call's reply: rule cards plus what it saw."""

    rules: list[RuleCard] = Field(default_factory=list)
    coveredAreas: list[str] = Field(default_factory=list)
    injectionSuspects: list[str] = Field(default_factory=list)


class RefereeVerdict(BaseModel):
    """One rule's citation verdict: confirmed / refuted / wrong-citation."""

    ruleRef: str  # "source | name" — matches the fenced spec the referee got
    verdict: Literal["confirmed", "refuted", "wrong-citation"]
    reason: str
    correctedSource: str | None = None
    injectionSuspected: str | None = None


class RefereeBatch(BaseModel):
    verdicts: list[RefereeVerdict] = Field(default_factory=list)


class P0Judgement(BaseModel):
    """One judge's view of one P0 rule (compliance lens or fidelity lens)."""

    p0Justified: bool
    faithful: bool
    reason: str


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
    dataObjects: list[DataObject] = Field(default_factory=list)


class ConsolidateGroup(BaseModel):
    """Indices refer to the numbered list the consolidation prompt was given."""

    keep: int
    merge: list[int] = Field(default_factory=list)


class ConsolidateGroups(BaseModel):
    groups: list[ConsolidateGroup] = Field(default_factory=list)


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


class RuleCatalog(BaseModel):
    """``analysis/rules_result.json`` — Stage A's whole output."""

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
