"""Project configuration (``derive-spec.yaml`` at the workspace root).

Separates the **source** repo (the legacy app being extracted) from the **target** repo (the Modulith,
whose OpenSpec receives the rendered specs). The intended layout puts the workspace in the target repo and
points ``source_root`` at the legacy repo. When neither is set both default to the workspace root.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml

from derive_spec.workspace import PROJECT_CONFIG, Workspace, atomic_write_text

CONFIG_NAME = PROJECT_CONFIG
DEFAULT_CHAR_BUDGET = 60_000
DEFAULT_P0_SHARE_MAX = 0.25  # the code-modernization plugin's "more than one in four P0, re-rate" rule
DEFAULT_EXPAND_BUDGET = 3
DEFAULT_MAX_RETRIES = 2

TECHNICAL_SUBPACKAGES = {
    "api",
    "gateways",
    "util",
    "utils",
    "config",
    "constants",
    "dto",
    "dtos",
    "domain",
    "repository",
    "repositories",
    "service",
    "ports",
    "adapter",
    "adapters",
    "exception",
    "exceptions",
    "base",
    "storage",
}


@dataclass
class ProjectConfig:
    source_root: str | None = None  # None = not configured (the workspace root)
    target_root: str | None = None
    output_dir: str | None = None  # None = deliverables (rendered openspec tree, reports) root at the ws root
    char_budget: int = DEFAULT_CHAR_BUDGET
    expand_budget: int = DEFAULT_EXPAND_BUDGET
    max_retries: int = DEFAULT_MAX_RETRIES
    p0_share_max: float = DEFAULT_P0_SHARE_MAX  # proposal check warns P_P0_SHARE above this share of P0s
    judge_priority_counts: bool = False  # the judge's P0/P1/P2 fills in unrated statements only when true
    technical_subpackages: list[str] = field(default_factory=lambda: sorted(TECHNICAL_SUBPACKAGES))

    def source(self, ws_root: Path) -> Path:
        return anchor(ws_root, self.source_root)

    def target(self, ws_root: Path) -> Path:
        return anchor(ws_root, self.target_root)

    def output(self, ws_root: Path) -> Path:
        return anchor(ws_root, self.output_dir)


def p0_share_max(config: ProjectConfig) -> float:
    """The configured ``p0_share_max``; ``ValueError`` (a usage error) unless it is a number in (0, 1]."""
    value = config.p0_share_max
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= 1:
        raise ValueError(
            f"p0_share_max in {CONFIG_NAME} must be a number greater than 0 and at most 1 (got {value!r})"
        )
    return float(value)


def judge_counts_for(ws_root: Path) -> bool:
    """``judge_priority_counts`` for the workspace at ``ws_root`` (``ValueError`` on a non-boolean value)."""
    return judge_priority_counts(load(ws_root))


def judge_priority_counts(config: ProjectConfig) -> bool:
    """The configured ``judge_priority_counts``; ``ValueError`` (a usage error) unless it is true or false."""
    value = config.judge_priority_counts
    if not isinstance(value, bool):
        raise ValueError(f"judge_priority_counts in {CONFIG_NAME} must be true or false (got {value!r})")
    return value


def anchor(ws_root: Path, value: str | Path | None) -> Path:
    """A configured path: relative ones resolve against the workspace root, absolute/``~`` ones as given."""
    if value is None or str(value) == "":
        return ws_root.resolve()
    return (ws_root / Path(value).expanduser()).resolve()


def load(ws_root: Path) -> ProjectConfig:
    path = ws_root / CONFIG_NAME
    if not path.exists():
        return ProjectConfig()
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    known = ProjectConfig()
    out = {**asdict(known), **{k: v for k, v in raw.items() if k in asdict(known)}}
    return ProjectConfig(**out)


def resolve_source(ws_root: Path, explicit: Path | None = None) -> Path:
    """The legacy repo evidence paths point into: ``--source-root``, else ``source_root`` from
    ``derive-spec.yaml``, else the workspace root."""
    return explicit.expanduser().resolve() if explicit else load(ws_root).source(ws_root)


def resolve_target(ws_root: Path, explicit: Path | None = None) -> Path:
    """The Modulith repo: ``--target-root``/``--modulith``, else ``target_root``, else the workspace root."""
    return explicit.expanduser().resolve() if explicit else load(ws_root).target(ws_root)


def resolve_output(ws_root: Path, explicit: Path | None = None) -> Path:
    """Where deliverables (the rendered openspec tree, reports) root: ``--output-dir``, else
    ``output_dir`` from ``derive-spec.yaml``, else the workspace root.

    The directory may not exist yet (``docs/`` typically does not at setup time); callers create
    it on write."""
    return explicit.expanduser().resolve() if explicit else load(ws_root).output(ws_root)


def configure(ws: Workspace, **paths: str) -> Path:
    """Set path keys in ``derive-spec.yaml`` as given, keeping every other key the user wrote."""
    path = ws.root / CONFIG_NAME
    with ws.lock():
        raw = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.exists() else {}
        raw.update(paths)
        atomic_write_text(path, yaml.safe_dump(raw, sort_keys=False))
    return path
