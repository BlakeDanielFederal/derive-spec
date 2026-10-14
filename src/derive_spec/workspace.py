"""Workspace layout inside the analyzed repository, plus safe-write helpers.

Everything derive-spec produces lives under the target repo: working state in ``.derive-spec/``,
deliverables in ``openspec/``, ``traceability/`` and ``reports/``.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from filelock import FileLock

STATE_DIR = ".derive-spec"
ARCH_MAP = "architecture-map.yaml"
PROJECT_CONFIG = "derive-spec.yaml"
LOCK_TIMEOUT_S = 60


@dataclass(frozen=True)
class Workspace:
    root: Path

    @property
    def state(self) -> Path:
        return self.root / STATE_DIR

    @property
    def arch_map(self) -> Path:
        return self.root / ARCH_MAP

    @property
    def config(self) -> Path:
        return self.state / "config.yaml"

    @property
    def cpg_dir(self) -> Path:
        return self.state / "cpg"

    @property
    def index_dir(self) -> Path:
        return self.state / "index"

    @property
    def assignment(self) -> Path:
        return self.state / "assignment.json"

    @property
    def bundles_dir(self) -> Path:
        return self.state / "bundles"

    @property
    def statements_dir(self) -> Path:
        return self.state / "statements"

    @property
    def ledger(self) -> Path:
        return self.state / "ledger.json"

    @property
    def integrations_dir(self) -> Path:
        return self.state / "integrations"

    @property
    def specs_dir(self) -> Path:
        return self.root / "openspec" / "specs"

    @property
    def traceability_dir(self) -> Path:
        return self.root / "traceability"

    @property
    def reports_dir(self) -> Path:
        return self.root / "reports"

    def statements_file(self, module: str, feature_package: str) -> Path:
        return self.statements_dir / module / f"{feature_package}.json"

    def rel(self, path: Path) -> str:
        """Repo-relative POSIX path, the form used in evidence citations."""
        return path.resolve().relative_to(self.root.resolve()).as_posix()

    @contextmanager
    def lock(self) -> Iterator[None]:
        """Exclusive lock for anything that mutates the store or ledger (parallel drafters)."""
        self.state.mkdir(parents=True, exist_ok=True)
        with FileLock(str(self.state / ".lock"), timeout=LOCK_TIMEOUT_S):
            yield

    def git_commit(self) -> str | None:
        try:
            out = subprocess.run(
                ["git", "-C", str(self.root), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                check=True,
            )
        except (OSError, subprocess.CalledProcessError):
            return None
        return out.stdout.strip() or None


def find_workspace(start: Path | None = None) -> Path | None:
    """Nearest dir at or above ``start`` holding an architecture map, a state dir, or ``derive-spec.yaml``."""
    here = (start or Path.cwd()).resolve()
    for candidate in (here, *here.parents):
        if (
            (candidate / ARCH_MAP).exists()
            or (candidate / STATE_DIR).is_dir()
            or (candidate / PROJECT_CONFIG).exists()
        ):
            return candidate
    return None


def find_root(start: Path | None = None) -> Path:
    """The nearest workspace (see ``find_workspace``), else the nearest ``.git`` dir, else ``start``."""
    here = (start or Path.cwd()).resolve()
    found = find_workspace(here)
    if found is not None:
        return found
    for candidate in (here, *here.parents):
        if (candidate / ".git").exists():
            return candidate
    return here


def atomic_write_text(path: Path, text: str) -> None:
    """Write via a temp file in the same dir and ``os.replace`` so readers never see partial files."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def atomic_write_json(path: Path, data: Any) -> None:
    atomic_write_text(path, json.dumps(data, indent=2, ensure_ascii=False, sort_keys=False) + "\n")


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))
