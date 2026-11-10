"""Configuration: derive-spec.yaml (or explicit --config), validated by pydantic.

YAML keys are snake_case field names. Resolution order (v1 precedent):
flag → config file → defaults.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, field_validator

CONFIG_FILENAME = "derive-spec.yaml"

RunnerType = Literal["claude", "copilot", "codex", "gemini", "custom"]


class RunnerConfig(BaseModel):
    type: RunnerType = "claude"
    model: str | None = None
    # custom runner: shlex-split prefix; {prompt} placeholder or stdin
    command: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    # appended by every adapter at a sensible spot (covers version drift: --model, --json, ...)
    extra_args: list[str] = Field(default_factory=list)
    max_parallel: int = 4
    retries: int = 2  # repair attempts after the first execution (cap: 1 + retries ≤ 3)
    timeout_s: int = 600

    @field_validator("max_parallel")
    @classmethod
    def _parallel_positive(cls, value: int) -> int:
        if value < 1:
            raise ValueError("max_parallel must be >= 1")
        return value

    @field_validator("retries")
    @classmethod
    def _retries_bounded(cls, value: int) -> int:
        if not 0 <= value <= 2:
            raise ValueError("retries must be between 0 and 2 (max 3 executions per call)")
        return value


class ExtractConfig(BaseModel):
    batch_size: int = 8  # extractor calls per ordered barrier; plugin cap 16
    referee_batch_size: int = 6  # rules per referee call (cards carry their cited lines); 1 = plugin fidelity
    max_rounds: int = 2  # lens mode; plugin cap 8
    # Slice a big estate: a glob matched against shard names and file paths
    # (a plain name also matches what lies beneath it). Empty = whole tree.
    module_pattern: str = ""

    @field_validator("batch_size")
    @classmethod
    def _batch_bounded(cls, value: int) -> int:
        if not 1 <= value <= 16:
            raise ValueError("batch_size must be between 1 and 16")
        return value

    @field_validator("referee_batch_size")
    @classmethod
    def _referee_bounded(cls, value: int) -> int:
        if not 1 <= value <= 32:
            raise ValueError("referee_batch_size must be between 1 and 32")
        return value

    @field_validator("max_rounds")
    @classmethod
    def _rounds_bounded(cls, value: int) -> int:
        if not 1 <= value <= 8:
            raise ValueError("max_rounds must be between 1 and 8")
        return value


class ActsConfig(BaseModel):
    batch_size: int = 6  # rules per act-drafting call (`ds2 acts draft`); each card carries its cited lines

    @field_validator("batch_size")
    @classmethod
    def _batch_bounded(cls, value: int) -> int:
        if not 1 <= value <= 16:
            raise ValueError("acts.batch_size must be between 1 and 16")
        return value


class SitePattern(BaseModel):
    kind: Literal["branch", "raise", "route", "write"]
    glob: str = "**/*"  # matched against repo-relative paths (and file names)
    regex: str

    @field_validator("regex")
    @classmethod
    def _regex_compiles(cls, value: str) -> str:
        try:
            re.compile(value)
        except re.error as exc:
            raise ValueError(f"sites.patterns: invalid regular expression {value!r}: {exc}") from exc
        return value


class SitesConfig(BaseModel):
    # project-declared decision sites for `ds2 sites build`; the only source of `write` sites
    patterns: list[SitePattern] = Field(default_factory=list)


class BudgetsConfig(BaseModel):
    max_calls: int = 600
    max_cost_usd: float | None = None  # enforced where the runner reports cost
    shard_cap: int = 200  # refuse estates beyond this many shards (recorded, exit 2)


class TargetConfig(BaseModel):
    stack: str | None = None
    architecture: Path | None = None


class OpenSpecConfig(BaseModel):
    context: str = (
        "Specifications derived from a legacy codebase by derive-spec: every requirement "
        "traces to a cited file:line range in the legacy source and was verified by a "
        "second reader. Treat requirements as behavior contracts; suspected defects and "
        "open questions live in design.md, never in SHALL text."
    )


class Config(BaseModel):
    source: Path | None = None
    output_dir: Path | None = None
    runner: RunnerConfig = Field(default_factory=RunnerConfig)
    extract: ExtractConfig = Field(default_factory=ExtractConfig)
    acts: ActsConfig = Field(default_factory=ActsConfig)
    sites: SitesConfig = Field(default_factory=SitesConfig)
    budgets: BudgetsConfig = Field(default_factory=BudgetsConfig)
    target: TargetConfig = Field(default_factory=TargetConfig)
    openspec: OpenSpecConfig = Field(default_factory=OpenSpecConfig)


def load_config(path: Path) -> Config:
    """Load and validate a config file; errors become E_CONFIG findings upstream.

    Every failure — unreadable, not YAML, not a mapping, not the config's shape —
    raises ``ValueError`` naming the file."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError(f"{path}: cannot read the config file: {exc}") from exc
    except yaml.YAMLError as exc:
        raise ValueError(f"{path}: not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path}: config must be a YAML mapping")
    try:
        return Config.model_validate(data)
    except ValueError as exc:  # pydantic's ValidationError
        raise ValueError(f"{path}: {exc}") from exc


def find_config(start: Path) -> Path | None:
    """Nearest derive-spec.yaml at or above ``start``."""
    for candidate in [start, *start.resolve().parents]:
        probe = candidate / CONFIG_FILENAME
        if probe.is_file():
            return probe
    return None
