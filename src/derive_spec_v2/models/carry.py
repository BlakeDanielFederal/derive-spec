"""The carry plan — a prior run's answers and judgments matched to this run's rules.

Written once by ``ds2 packet build <run> --carry-from <prior-run>`` into
``<run>/.derive-spec/carry.json`` and read by every later packet build, ingest,
``packet status``, and tracker build. It records what was matched and why; it
records no decision — a carried answer counts only once a person ingests it.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from derive_spec_v2.state import STATE_DIRNAME
from derive_spec_v2.textio import write_text_atomic

CARRY_FILENAME = "carry.json"
# two rules match when their same-file line ranges overlap by at least this
# share of the lines they span together (Jaccard); fixed, recorded per plan
MATCH_THRESHOLD = 0.5


class CarriedSource(BaseModel):
    """One prior-run key carried onto a rule of this run."""

    key: str  # the prior run's key: RULE-NNN or a hand key <change-id>/hN
    overlap: float
    name: str = ""
    given: str = ""
    when: str = ""
    then: str = ""
    citation: str = ""
    disposition: str | None = None  # the prior run's latest answer, if any
    note: str = ""
    # what the prior run's operator did in its target: refuted | correction |
    # evidence-only, or "added" for a hand-added key this run found again
    judgment: str | None = None


class CarryItem(BaseModel):
    ruleId: str  # this run's rule
    sources: list[CarriedSource] = Field(default_factory=list)

    def answers(self) -> list[CarriedSource]:
        return [source for source in self.sources if source.disposition]


class UnmatchedAnswer(BaseModel):
    key: str
    disposition: str
    note: str = ""
    nearest: str | None = None  # this run's rule with the highest (sub-threshold) overlap
    nearestOverlap: float = 0.0


class CarryPlan(BaseModel):
    fromRun: str  # the prior run's directory
    fromRunId: str
    fingerprint: str  # the source manifest both runs share
    threshold: float = MATCH_THRESHOLD
    at: str = ""
    items: list[CarryItem] = Field(default_factory=list)
    unmatched: list[UnmatchedAnswer] = Field(default_factory=list)

    def by_rule(self) -> dict[str, CarryItem]:
        return {item.ruleId: item for item in self.items}


def carry_path(run_dir: Path) -> Path:
    return run_dir / STATE_DIRNAME / CARRY_FILENAME


def load_carry(run_dir: Path) -> CarryPlan | None:
    """The run's carry plan; None when it never carried (or the file is unreadable)."""
    path = carry_path(run_dir)
    if not path.is_file():
        return None
    try:
        return CarryPlan.model_validate_json(path.read_text(encoding="utf-8"))
    except ValueError:
        return None


def carried_rule_ids(run_dir: Path) -> set[str]:
    plan = load_carry(run_dir)
    return set(plan.by_rule()) if plan else set()


def write_carry(run_dir: Path, plan: CarryPlan) -> Path:
    path = carry_path(run_dir)
    write_text_atomic(path, plan.model_dump_json(indent=1))
    return path
