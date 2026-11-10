"""Drafted acts: the store and the hash every evidence record is compared with.

``analysis/acts.json`` is the run's store, rewritten whole by ``ds2 acts draft``
from the journaled replies and the mechanical checks. ``act_hash`` is computed
the same way by the generated harness (D12): sha256 of the entry as canonical
JSON, so evidence counts only for the act it witnessed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from derive_spec_v2.models.acts import ActsFile
from derive_spec_v2.textio import canonical_json, sha256_text, write_text_atomic

ANALYSIS_SUBDIR = "analysis"
ACTS_FILENAME = "acts.json"
LEGACY_CHECK_SUBDIR = "legacy-check"


def act_hash(entry: dict[str, Any] | None) -> str:
    """sha256 of a stored act entry as canonical JSON; ``""`` for no drafted act
    (a hand-written act has no hash)."""
    if not entry or not entry.get("steps"):
        return ""
    return sha256_text(canonical_json(entry))


def acts_path(output_dir: Path) -> Path:
    return output_dir / ANALYSIS_SUBDIR / ACTS_FILENAME


def read_acts_file(path: Path) -> ActsFile | None:
    """An acts file, or None when absent. An unreadable one raises ``ValueError``
    naming the file."""
    if not path.is_file():
        return None
    try:
        return ActsFile.model_validate(json.loads(path.read_text(encoding="utf-8", errors="replace")))
    except (OSError, ValueError, ValidationError) as exc:
        raise ValueError(f"{path}: not a readable acts file ({str(exc).splitlines()[0]})") from exc


def load_acts(output_dir: Path) -> ActsFile | None:
    return read_acts_file(acts_path(output_dir))


def render_acts(acts: ActsFile) -> str:
    return json.dumps(acts.model_dump(mode="json"), indent=1, ensure_ascii=False) + "\n"


def write_acts(path: Path, acts: ActsFile) -> Path:
    write_text_atomic(path, render_acts(acts))
    return path


__all__ = [
    "ACTS_FILENAME",
    "ANALYSIS_SUBDIR",
    "LEGACY_CHECK_SUBDIR",
    "act_hash",
    "acts_path",
    "load_acts",
    "read_acts_file",
    "render_acts",
    "write_acts",
]
