"""Configuration: derive-spec.yaml (or explicit --config), validated by pydantic.

YAML keys are snake_case field names. Resolution order (v1 precedent):
flag → config file → defaults. Every command reads the file, and every option that
configures behavior has a key here (add-config-for-every-cli-option, D2); a key the
config does not define is refused (D7), so a misspelling never runs on a default.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

CONFIG_FILENAME = "derive-spec.yaml"

RunnerType = Literal["claude", "copilot", "codex", "gemini", "custom"]
# the harness interfaces (`parity.templates.INTERFACES`; a test keeps the two equal)
ParityInterfaceName = Literal["state", "http"]


class _Strict(BaseModel):
    """Every section refuses a key it does not define (D7)."""

    model_config = ConfigDict(extra="forbid")


class RunnerConfig(_Strict):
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


class ExtractConfig(_Strict):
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


class ActsConfig(_Strict):
    batch_size: int = 6  # rules per act-drafting call (`ds2 acts draft`); each card carries its cited lines

    @field_validator("batch_size")
    @classmethod
    def _batch_bounded(cls, value: int) -> int:
        if not 1 <= value <= 16:
            raise ValueError("acts.batch_size must be between 1 and 16")
        return value


class SitePattern(_Strict):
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


class SitesConfig(_Strict):
    # project-declared decision sites for `ds2 sites build`; the only source of `write` sites
    patterns: list[SitePattern] = Field(default_factory=list)
    file: str | None = None  # `ds2 sites status --file`: report only files matching this glob
    all: bool = False  # `ds2 sites status --all`: list every open site


class BudgetsConfig(_Strict):
    max_calls: int = 600
    max_cost_usd: float | None = None  # enforced where the runner reports cost
    shard_cap: int = 200  # refuse estates beyond this many shards (recorded, exit 2)


class TargetConfig(_Strict):
    stack: str | None = None
    architecture: Path | None = None


class OpenSpecConfig(_Strict):
    context: str = (
        "Specifications derived from a legacy codebase by derive-spec: every requirement "
        "traces to a cited file:line range in the legacy source and was verified by a "
        "second reader. Treat requirements as behavior contracts; suspected defects and "
        "open questions live in design.md, never in SHALL text."
    )


class RunConfig(_Strict):
    # `--resume` on run, extract, group and propose: continue the run in the output dir
    resume: bool = False


class ProposeConfig(_Strict):
    only: str | None = None  # `ds2 propose --only`: one group slug


def _database_name(value: str | None, key: str) -> str | None:
    from derive_spec_v2.parity import DATABASE_NAME  # the flags' rule; imported late (parity is heavy)

    if value is not None and not DATABASE_NAME.fullmatch(value):
        raise ValueError(f"parity.{key} must be a plain database name, not {value!r}")
    return value


class ParityConfig(_Strict):
    """The values the matching flags would give (D5): applied exactly as the flags, so they
    are recorded in the workspace's openspec/config.yaml, which stays the record."""

    interface: ParityInterfaceName | None = None  # --interface (parity prepare)
    legacy_database: str | None = None  # --legacy-database (acts draft, parity prepare)
    modern_database: str | None = None  # --modern-database (acts draft, parity prepare)

    @field_validator("legacy_database")
    @classmethod
    def _legacy_name(cls, value: str | None) -> str | None:
        return _database_name(value, "legacy_database")

    @field_validator("modern_database")
    @classmethod
    def _modern_name(cls, value: str | None) -> str | None:
        return _database_name(value, "modern_database")


class PacketConfig(_Strict):
    group: str | None = None  # `ds2 packet build --group`
    carry_from: Path | None = None  # `ds2 packet build --carry-from`


class HandoffConfig(_Strict):
    into: Path | None = None  # `ds2 handoff export --into`: the target repo
    tools: str | None = None  # `ds2 handoff export --tools`
    change: str | None = None  # `ds2 handoff check --change`


SkillsAgent = Literal["claude", "copilot", "both"]


class SkillsConfig(_Strict):
    into: Path | None = None  # `ds2 skills install|list --into`: the workspace (default: cwd)
    # `ds2 skills install|list --agent`: which agent's copies; None = the agents the workspace's
    # skills record already holds, else copilot (add-copilot-cli-skills D4)
    agent: SkillsAgent | None = None


class TrackerCommandsConfig(_Strict):
    """The tracker commands' options (estate data stays in tracker.toml)."""

    home: Path | None = None  # --home; None = ./derived-specs/tracker
    stall_minutes: float = 15.0  # --stall-minutes (build, health, watch)
    interval: float = 5.0  # --interval (watch): seconds between polls
    once: bool = False  # --once (watch)
    until_done: bool = False  # --until-done (watch)

    @field_validator("stall_minutes", "interval")
    @classmethod
    def _positive(cls, value: float) -> float:
        if value <= 0:
            raise ValueError(POSITIVE_MESSAGE)
        return value


# the keys whose value must be greater than 0, in the file and on the command line (D10)
POSITIVE_KEYS = frozenset({"tracker.stall_minutes", "tracker.interval"})
POSITIVE_MESSAGE = "must be greater than 0"


class OutputConfig(_Strict):
    # `--json` on every command; `--no-json` turns it off for one call
    json_: bool = Field(False, alias="json")


# the sections that configure a command, not a run: left out of the config a run records
COMMAND_SECTIONS = frozenset({"run", "propose", "parity", "packet", "handoff", "skills", "tracker", "output"})


class Config(_Strict):
    source: Path | None = None
    output_dir: Path | None = None
    runner: RunnerConfig = Field(default_factory=RunnerConfig)
    extract: ExtractConfig = Field(default_factory=ExtractConfig)
    acts: ActsConfig = Field(default_factory=ActsConfig)
    sites: SitesConfig = Field(default_factory=SitesConfig)
    budgets: BudgetsConfig = Field(default_factory=BudgetsConfig)
    target: TargetConfig = Field(default_factory=TargetConfig)
    openspec: OpenSpecConfig = Field(default_factory=OpenSpecConfig)
    run: RunConfig = Field(default_factory=RunConfig)
    propose: ProposeConfig = Field(default_factory=ProposeConfig)
    parity: ParityConfig = Field(default_factory=ParityConfig)
    packet: PacketConfig = Field(default_factory=PacketConfig)
    handoff: HandoffConfig = Field(default_factory=HandoffConfig)
    skills: SkillsConfig = Field(default_factory=SkillsConfig)
    tracker: TrackerCommandsConfig = Field(default_factory=TrackerCommandsConfig)
    output: OutputConfig = Field(default_factory=OutputConfig)

    def recorded(self) -> str:
        """The config a run records in its state: run settings only, so a run's state is
        what it was before the command sections existed (D9)."""
        exclude: dict = {"source": True, "output_dir": True, "sites": {"file", "all"}}
        exclude |= {section: True for section in COMMAND_SECTIONS}
        return self.model_dump_json(exclude=exclude)


def config_keys(model: type[BaseModel] = Config, prefix: str = "") -> list[str]:
    """Every dotted key the config defines, leaves only (``runner.type``, ``output.json``)."""
    keys: list[str] = []
    for name, field in model.model_fields.items():
        key = prefix + (field.alias or name)
        annotation = field.annotation
        if isinstance(annotation, type) and issubclass(annotation, BaseModel):
            keys += config_keys(annotation, key + ".")
        else:
            keys.append(key)
    return keys


def config_value(cfg: BaseModel, key: str) -> object:
    """The value at a dotted key (by YAML name, so ``output.json`` finds ``json_``)."""
    value: object = cfg
    for part in key.split("."):
        assert isinstance(value, BaseModel), key
        fields = type(value).model_fields
        name = next((n for n, f in fields.items() if (f.alias or n) == part), None)
        if name is None:
            raise KeyError(key)
        value = getattr(value, name)
    return value


def _describe(exc: ValidationError) -> str:
    """One line per problem, naming the dotted key: an unknown key as such (D7)."""
    problems = []
    for err in exc.errors():
        key = ".".join(str(part) for part in err["loc"])
        if err["type"] == "extra_forbidden":
            problems.append(f"unknown key '{key}'")
        else:
            problems.append(f"{key}: {err['msg']} (got {err['input']!r})")
    return "; ".join(problems)


def load_config(path: Path) -> Config:
    """Load and validate a config file; errors become E_CONFIG findings upstream.

    Every failure — unreadable, not YAML, not a mapping, not the config's shape, a key
    the config does not define — raises ``ValueError`` naming the file (and the key)."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError(f"{path}: cannot read the config file: {exc}") from exc
    except yaml.YAMLError as exc:
        raise ValueError(f"{path}: not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path}: config must be a YAML mapping")
    try:
        cfg = Config.model_validate(data)
    except ValidationError as exc:
        raise ValueError(f"{path}: {_describe(exc)}") from exc
    _anchor(cfg, path.parent)
    return cfg


# the keys that name a filesystem path; a relative one in the file is relative to the file
# (D10), while a flag's stays relative to the working directory. `sites.file` is a glob over
# repo-relative paths, not one of them.
PATH_KEYS = (
    "source",
    "output_dir",
    "target.architecture",
    "tracker.home",
    "packet.carry_from",
    "handoff.into",
    "skills.into",
)


def _anchor(cfg: Config, base: Path) -> None:
    """Make each relative path the file sets relative to the file's directory, so a file
    found from a subdirectory (or named by --config elsewhere) means what it says."""
    for key in PATH_KEYS:
        *sections, leaf = key.split(".")
        owner: BaseModel = cfg
        for section in sections:
            owner = getattr(owner, section)
        value = getattr(owner, leaf)
        if value is not None:
            value = value.expanduser()
            setattr(owner, leaf, value if value.is_absolute() else base.absolute() / value)


def find_config(start: Path) -> Path | None:
    """Nearest derive-spec.yaml at or above ``start``."""
    for candidate in [start, *start.resolve().parents]:
        probe = candidate / CONFIG_FILENAME
        if probe.is_file():
            return probe
    return None
