"""The reset's table list (add-database-reset-and-act-checks D2, D3).

``analysis/reset.json`` names the database tables the legacy application writes,
drafted by one runner call and checked mechanically, so ds2 can generate an
``align.py`` that truncates them before every run of an act.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from derive_spec_v2.textio import write_text_atomic

RESET_FILENAME = "reset.json"
_PART = r"[A-Za-z_][A-Za-z0-9_]{0,62}"
TABLE_NAME = re.compile(rf"(?:{_PART}\.)?{_PART}")  # used with fullmatch: safe unquoted in SQL (D3)
ENGINE = "postgresql"


class ResetTables(BaseModel):
    """The reset call's reply. ``tables`` is required: a ``{}`` reply gets a repair."""

    tables: list[str]
    notes: str = ""


class DroppedTable(BaseModel):
    name: str
    reason: str


class ResetFile(BaseModel):
    runId: str = ""
    engine: str = ENGINE
    tables: list[str] = Field(default_factory=list)
    dropped: list[DroppedTable] = Field(default_factory=list)


def reset_path(output_dir: Path) -> Path:
    return output_dir / "analysis" / RESET_FILENAME


def load_reset(output_dir: Path) -> ResetFile | None:
    """The run's table list, or None when it was never drafted. An unreadable file
    raises ``ValueError`` naming it."""
    path = reset_path(output_dir)
    if not path.is_file():
        return None
    try:
        return ResetFile.model_validate(json.loads(path.read_text(encoding="utf-8", errors="replace")))
    except (OSError, ValueError, ValidationError) as exc:
        raise ValueError(f"{path}: not a readable reset file ({str(exc).splitlines()[0]})") from exc


def write_reset(output_dir: Path, reset: ResetFile) -> Path:
    path = reset_path(output_dir)
    write_text_atomic(path, json.dumps(reset.model_dump(mode="json"), indent=1) + "\n")
    return path
