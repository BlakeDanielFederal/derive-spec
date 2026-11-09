"""The parity store — a run's recorded behavioral-witness verdicts per rule.

Append-only, latest-per-rule wins, scoped to one run (like dispositions). The
CLI records and validates; execution stays with the project's runtime.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from filelock import FileLock
from pydantic import BaseModel, Field

from derive_spec_v2.models.disposition import UnreadableStoreError
from derive_spec_v2.state import STATE_DIRNAME
from derive_spec_v2.textio import write_text_atomic

PARITY_FILENAME = "parity.json"
VERDICTS = ("same", "meets", "expected_diff", "failed")


class ParityVerdict(BaseModel):
    ruleId: str
    change: str  # the change id (derive-<slug>) the verdict closes
    verdict: Literal["same", "meets", "expected_diff", "failed"]
    expectedNote: str = ""  # the disposition note backing an expected_diff
    runId: str = ""  # the parity RUN (the harness run), not the ds2 run
    date: str = ""
    # sha256 of the scenario the verdict witnessed (echoed by the harness, else the
    # scenario current at record time); a mismatch with today's scenario is stale
    scenarioHash: str = ""


class ParityFile(BaseModel):
    records: list[ParityVerdict] = Field(default_factory=list)


def parity_path(output_dir: Path) -> Path:
    return output_dir / STATE_DIRNAME / PARITY_FILENAME


def load_parity(output_dir: Path) -> ParityFile:
    """The run's verdicts; empty only when the file is missing. A file that exists but
    is not a parity store raises ``UnreadableStoreError``: reading it as empty would hide
    every recorded verdict, and the next append would write over them (D15)."""
    path = parity_path(output_dir)
    if not path.exists():
        return ParityFile()
    try:
        return ParityFile.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:  # a pydantic ValidationError is a ValueError
        raise UnreadableStoreError.reading(path, exc, store="parity") from exc


def latest_verdicts(store: ParityFile) -> dict[tuple[str, str], ParityVerdict]:
    """Newest verdict per (change, ruleId)."""
    latest: dict[tuple[str, str], ParityVerdict] = {}
    for record in store.records:
        latest[(record.change, record.ruleId)] = record
    return latest


def append_verdicts(output_dir: Path, records: list[ParityVerdict]) -> None:
    """Append under the workspace lock; atomic rewrite so readers never see partial.
    Raises ``UnreadableStoreError`` (writing nothing) over a store it cannot read."""
    if not records:
        return
    path = parity_path(output_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(path) + ".lock"):
        store = load_parity(output_dir)
        store.records.extend(records)
        write_text_atomic(path, store.model_dump_json(indent=1))


def today() -> str:
    return datetime.now(UTC).date().isoformat()
