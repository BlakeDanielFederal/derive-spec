"""The dispositions store — a run's recorded product decisions per rule.

Append-only, latest-answer-wins, scoped to one run (rule ids never cross
runs). The store is optional steering: absent, the pipeline runs
keep-by-default.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from filelock import FileLock
from pydantic import BaseModel, Field, ValidationError

from derive_spec_v2.findings import Finding, error
from derive_spec_v2.state import STATE_DIRNAME
from derive_spec_v2.textio import one_line, write_text_atomic

DISPOSITIONS_FILENAME = "dispositions.json"
VOCABULARY = ("keep", "change", "skip", "not-sure")


class CarriedFrom(BaseModel):
    """The prior run's answers this one was given beside (packet carry-over)."""

    run: str  # the prior run's id
    keys: list[str] = Field(default_factory=list)


class DispositionEntry(BaseModel):
    ruleId: str
    disposition: Literal["keep", "change", "skip", "not-sure"]
    note: str = ""
    at: str = ""
    packet: str = ""  # sha256 of the ingested packet text (provenance)
    provenance: str = ""  # "set" for a one-shot `ds2 packet set`; empty for an ingested packet
    carriedFrom: CarriedFrom | None = None  # set when the packet item carried a prior run's answers


class DispositionsFile(BaseModel):
    entries: list[DispositionEntry] = Field(default_factory=list)


class UnreadableStoreError(Exception):
    """A run store (``dispositions.json``, or ``parity.json`` with ``store="parity"``)
    exists but is not that store (D15)."""

    def __init__(self, path: Path, reason: str, store: str = "dispositions") -> None:
        super().__init__(f"{path}: {reason}")
        self.path, self.reason, self.store = path, reason, store

    @classmethod
    def reading(cls, path: Path, exc: Exception, store: str = "dispositions") -> UnreadableStoreError:
        """The error for ``exc``, raised while reading ``path``: a validation error names
        its first problem's location."""
        if isinstance(exc, ValidationError):
            problem = exc.errors()[0]
            at = ".".join(str(part) for part in problem["loc"])
            return cls(path, one_line(f"{at}: {problem['msg']}" if at else problem["msg"]), store)
        return cls(path, one_line(exc), store)

    @property
    def finding(self) -> Finding:
        return error(
            "E_CONFIG",
            f"{self.path.name} is not a readable {self.store} store ({self.reason}); fix or restore it "
            "by hand — ds2 neither reads it as empty nor writes over it",
            where=str(self.path),
        )


def store_path(output_dir: Path) -> Path:
    return output_dir / STATE_DIRNAME / DISPOSITIONS_FILENAME


def load_store(output_dir: Path) -> DispositionsFile:
    """The run's store; empty only when the file is missing. A file that exists but
    is not a store raises ``UnreadableStoreError``: reading it as empty would hide
    every recorded answer, and the next append would write over them (D15)."""
    path = store_path(output_dir)
    if not path.exists():
        return DispositionsFile()
    try:
        return DispositionsFile.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:  # a pydantic ValidationError is a ValueError
        raise UnreadableStoreError.reading(path, exc) from exc


def latest_answers(store: DispositionsFile) -> dict[str, DispositionEntry]:
    """The newest answer per rule id wins."""
    answers: dict[str, DispositionEntry] = {}
    for entry in store.entries:
        answers[entry.ruleId] = entry
    return answers


def append_entries(output_dir: Path, entries: list[DispositionEntry]) -> None:
    """Append under the workspace lock; atomic rewrite so readers never see partial.
    Raises ``UnreadableStoreError`` (writing nothing) over a store it cannot read."""
    if not entries:
        return
    path = store_path(output_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(path) + ".lock"):
        store = load_store(output_dir)
        store.entries.extend(entries)
        write_text_atomic(path, store.model_dump_json(indent=1))


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def stale_ids(store: DispositionsFile, known_ids: set[str]) -> list[str]:
    """Store ids the run's catalog no longer has — visible, never counted."""
    return sorted({entry.ruleId for entry in store.entries} - known_ids)
