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
    char_budget: int = DEFAULT_CHAR_BUDGET
    expand_budget: int = DEFAULT_EXPAND_BUDGET
    max_retries: int = DEFAULT_MAX_RETRIES
    technical_subpackages: list[str] = field(default_factory=lambda: sorted(TECHNICAL_SUBPACKAGES))

    def source(self, ws_root: Path) -> Path:
        return anchor(ws_root, self.source_root)

    def target(self, ws_root: Path) -> Path:
        return anchor(ws_root, self.target_root)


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


def configure(ws: Workspace, **paths: str) -> Path:
    """Set path keys in ``derive-spec.yaml`` as given, keeping every other key the user wrote."""
    path = ws.root / CONFIG_NAME
    with ws.lock():
        raw = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.exists() else {}
        raw.update(paths)
        atomic_write_text(path, yaml.safe_dump(raw, sort_keys=False))
    return path
