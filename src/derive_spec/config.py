"""Project configuration (``derive-spec.yaml`` at the workspace root).

Separates the **source** repo (the legacy app being extracted) from the **target** repo (the Modulith,
whose OpenSpec receives the rendered specs). When neither is set both default to the workspace root.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml

CONFIG_NAME = "derive-spec.yaml"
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
    source_root: str = "."
    target_root: str = "."
    char_budget: int = DEFAULT_CHAR_BUDGET
    expand_budget: int = DEFAULT_EXPAND_BUDGET
    max_retries: int = DEFAULT_MAX_RETRIES
    technical_subpackages: list[str] = field(default_factory=lambda: sorted(TECHNICAL_SUBPACKAGES))

    def source(self, ws_root: Path) -> Path:
        return (ws_root / self.source_root).resolve()

    def target(self, ws_root: Path) -> Path:
        return (ws_root / self.target_root).resolve()


def load(ws_root: Path) -> ProjectConfig:
    path = ws_root / CONFIG_NAME
    if not path.exists():
        return ProjectConfig()
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    known = ProjectConfig()
    out = {**asdict(known), **{k: v for k, v in raw.items() if k in asdict(known)}}
    return ProjectConfig(**out)
