"""Pydantic models for run state: stages, changes, target inputs, snapshots."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class Stage(StrEnum):
    EXTRACT = "extract"
    GROUP = "group"
    PROPOSE = "propose"


class StageStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class SourceSnapshot(BaseModel):
    files: int = 0
    loc: int = 0
    manifestSha: str = ""  # directories walked in name order
    # the same files in the filesystem's listing order — what runs fingerprinted
    # before the sorted walk recorded as manifestSha; kept only when it differs (D29)
    legacyManifestSha: str = ""
    # the legacy repo's git HEAD when the run started, and whether its tracked files had
    # uncommitted edits; empty / False for a plain directory or no git (D9)
    commit: str = ""
    dirty: bool = False

    def same_source(self, other: SourceSnapshot) -> bool:
        """Either recorded fingerprint of one equals either of the other's (D29)."""
        mine = {self.manifestSha, self.legacyManifestSha} - {""}
        return bool(mine & ({other.manifestSha, other.legacyManifestSha} - {""}))


class TargetInput(BaseModel):
    """Optional target architecture + stack, captured at run start for stability."""

    stack: str | None = None
    architectureMd: str | None = None


class ExtractStageState(BaseModel):
    status: StageStatus = StageStatus.PENDING
    mode: Literal["modules", "lenses", ""] = ""
    counts: dict[str, int] = Field(default_factory=dict)
    artifacts: list[str] = Field(default_factory=list)


class GroupStageState(BaseModel):
    status: StageStatus = StageStatus.PENDING
    artifacts: list[str] = Field(default_factory=list)
    counts: dict[str, int] = Field(default_factory=dict)


class ChangeStatus(BaseModel):
    changeId: str
    slug: str
    capability: str = ""
    bootstrap: bool = False
    status: Literal["pending", "partial", "gate-passed", "gate-failed"] = "pending"
    ruleIds: list[str] = Field(default_factory=list)
    artifacts: list[str] = Field(default_factory=list)
    gateAttempts: int = 0
    issues: list[str] = Field(default_factory=list)


class ProposeStageState(BaseModel):
    status: StageStatus = StageStatus.PENDING
    changes: list[ChangeStatus] = Field(default_factory=list)
    # slugs of groups whose every rule has a latest `skip` disposition: no change (additive)
    outOfScope: list[str] = Field(default_factory=list)


class ActsState(BaseModel):
    """What the newest `ds2 acts draft` stored (additive; not a pipeline stage)."""

    status: Literal["pending", "partial", "done"] = "pending"
    counts: dict[str, int] = Field(default_factory=dict)


class InvocationRecord(BaseModel):
    """One stage command over the run (additive): what ran, when, the runner calls it
    spent (journal replays are free), and the findings it reported — PIPELINE_REPORT.md
    lists every invocation's findings however often it is re-rendered."""

    command: str
    at: str
    calls: int = 0
    findings: list[dict[str, str | None]] = Field(default_factory=list)
    replayed: dict[str, int] = Field(default_factory=dict)  # journal replays per call template (D9)


class RunStateDoc(BaseModel):
    """``<out>/.derive-spec/state.json`` — the resumable record of one run."""

    runId: str
    created: str
    system: str
    source: str
    outputDir: str
    configSha256: str = ""
    runner: str = ""
    model: str | None = None
    target: TargetInput | None = None
    # the --pattern slice the run started with ("" = the whole estate); None = recorded
    # before D27, which also means the whole estate. A resume keeps it unless asked.
    modulePattern: str | None = None
    sourceSnapshot: SourceSnapshot = Field(default_factory=SourceSnapshot)
    extract: ExtractStageState = Field(default_factory=ExtractStageState)
    group: GroupStageState = Field(default_factory=GroupStageState)
    propose: ProposeStageState = Field(default_factory=ProposeStageState)
    acts: ActsState = Field(default_factory=ActsState)  # additive
    openItems: list[str] = Field(default_factory=list)
    findings: list[dict[str, str | None]] = Field(default_factory=list)  # never written; see invocations
    calls: int = 0  # every runner call the run's stage invocations spent (additive)
    invocations: list[InvocationRecord] = Field(default_factory=list)  # additive
