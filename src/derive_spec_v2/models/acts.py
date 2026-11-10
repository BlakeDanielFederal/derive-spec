"""Pydantic models for drafted acts: a rule's act as data (D3, D4, D16).

An act is ordered HTTP steps with captures, the responses the rule is about,
expectations restating the rule's THEN as checks, optional parameters with
drafted input cases, and one mutation of the rule's cited lines. The runner
drafts it; ds2 checks and stores it; the generated harness interprets it.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

ACTS_INTERFACE = "http"
MAX_STEPS = 12
MAX_EXPECTATIONS = 8
MAX_CASES = 6
OPERATORS = ("equals", "in", "exists", "absent", "contains")
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS")

_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

Operator = Literal["equals", "in", "exists", "absent", "contains"]


def _name(value: str, what: str) -> str:
    if not _NAME.match(value):
        raise ValueError(
            f"{what} '{value}' must be letters, digits and underscores, not starting with a digit"
        )
    return value


class Step(BaseModel):
    id: str
    method: str
    path: str
    json_: Any = Field(default=None, alias="json")
    body: str | None = None
    headers: dict[str, str] = Field(default_factory=dict)
    capture: dict[str, str] = Field(default_factory=dict)  # name -> status | body.<path> | headers.<name>
    compare: bool = False  # a response the rule is about

    model_config = {"populate_by_name": True}

    @field_validator("id")
    @classmethod
    def _id_is_a_name(cls, value: str) -> str:
        return _name(value, "step id")

    @field_validator("method")
    @classmethod
    def _method_known(cls, value: str) -> str:
        upper = value.strip().upper()
        if upper not in METHODS:
            raise ValueError(f"method must be one of {', '.join(METHODS)}")
        return upper

    @field_validator("capture")
    @classmethod
    def _capture_names(cls, value: dict[str, str]) -> dict[str, str]:
        for name in value:
            _name(name, "capture name")
        return value


class Expectation(BaseModel):
    at: str  # <step>.status | <step>.body.<path> | <step>.headers.<name> | state.<path>
    op: Operator
    value: Any = None


def _bounded_expectations(value: list[Expectation]) -> list[Expectation]:
    if len(value) > MAX_EXPECTATIONS:
        raise ValueError(f"at most {MAX_EXPECTATIONS} expectations")
    return value


class Case(BaseModel):
    """One drafted input case: parameter values and its own expectations (D16)."""

    id: str
    why: str = ""
    params: dict[str, Any] = Field(default_factory=dict)
    expect: list[Expectation] = Field(default_factory=list)

    @field_validator("id")
    @classmethod
    def _id_is_a_name(cls, value: str) -> str:
        return _name(value, "case id")

    @field_validator("expect")
    @classmethod
    def _expect_bounded(cls, value: list[Expectation]) -> list[Expectation]:
        return _bounded_expectations(value)


class Mutation(BaseModel):
    """An exact text replacement on one cited line (D9)."""

    file: str
    line: int = Field(ge=1)
    before: str = Field(min_length=1)
    after: str


class ActBody(BaseModel):
    steps: list[Step] = Field(default_factory=list)
    expect: list[Expectation] = Field(default_factory=list)
    params: dict[str, Any] = Field(default_factory=dict)
    cases: list[Case] = Field(default_factory=list)
    mutation: Mutation | None = None
    noMutationReason: str = ""
    hand: str = ""  # why the act cannot be expressed as HTTP steps; then no steps

    @field_validator("expect")
    @classmethod
    def _expect_bounded(cls, value: list[Expectation]) -> list[Expectation]:
        return _bounded_expectations(value)

    @field_validator("params")
    @classmethod
    def _param_names(cls, value: dict[str, Any]) -> dict[str, Any]:
        for name in value:
            _name(name, "parameter name")
        return value

    @model_validator(mode="after")
    def _shape(self) -> ActBody:
        if self.hand.strip():
            return self  # a hand entry carries only its reason
        if not 1 <= len(self.steps) <= MAX_STEPS:
            raise ValueError(f"an act holds between 1 and {MAX_STEPS} steps (or a `hand` reason)")
        ids = [step.id for step in self.steps]
        if len(set(ids)) != len(ids):
            raise ValueError("step ids must be unique in an act")
        if not any(step.compare for step in self.steps):
            raise ValueError("at least one step must be flagged `compare`")
        if len(self.cases) > MAX_CASES:
            raise ValueError(f"at most {MAX_CASES} cases")
        case_ids = [case.id for case in self.cases]
        if len(set(case_ids)) != len(case_ids):
            raise ValueError("case ids must be unique in an act")
        for case in self.cases:
            unknown = sorted(set(case.params) - set(self.params))
            if unknown:
                raise ValueError(f"case '{case.id}' sets undeclared parameter(s): {', '.join(unknown)}")
        return self

    @property
    def is_hand(self) -> bool:
        return bool(self.hand.strip()) or not self.steps


class DraftedAct(ActBody):
    """One act of a drafting reply, naming its rule."""

    ruleRef: str


class DraftedActs(BaseModel):
    """The drafting call's reply. ``acts`` is required: a ``{}`` reply gets a repair."""

    acts: list[DraftedAct]


class Act(ActBody):
    """A stored act, keyed by rule id."""

    key: str


class ActsFile(BaseModel):
    """``analysis/acts.json`` (and each change's ``parity/acts.json``)."""

    runId: str = ""
    interface: str = ACTS_INTERFACE
    acts: dict[str, dict[str, Any]] = Field(default_factory=dict)  # key -> the stored entry, as JSON


def stored(act: Act) -> dict[str, Any]:
    """The JSON entry written for an act: aliases, no empty optional fields, so the
    stored form (and its hash) does not move when a default is added later."""
    data = act.model_dump(mode="json", by_alias=True)
    entry: dict[str, Any] = {"key": data["key"]}
    if act.hand.strip():
        entry["hand"] = act.hand.strip()
        return entry
    entry["steps"] = [
        {name: value for name, value in step.items() if value not in (None, {}, False) or name == "path"}
        for step in data["steps"]
    ]
    for name in ("expect", "params", "cases"):
        if data[name]:
            entry[name] = data[name]
    if data["mutation"]:
        entry["mutation"] = data["mutation"]
    elif data["noMutationReason"]:
        entry["noMutationReason"] = data["noMutationReason"]
    return entry
