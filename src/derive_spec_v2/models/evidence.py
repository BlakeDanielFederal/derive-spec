"""The evidence store: what running a rule's act on legacy alone showed (D11).

``<out>/.derive-spec/evidence.json`` is append-only, keyed by rule key and kind
(the newest record wins). Evidence is about a rule and the legacy system, so it
exists before any change does and is not keyed by change. Each record carries
the hash of the scenario and of the act it witnessed (D12).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from filelock import FileLock
from pydantic import BaseModel, Field

from derive_spec_v2.models.disposition import UnreadableStoreError
from derive_spec_v2.state import STATE_DIRNAME
from derive_spec_v2.textio import write_text_atomic

EVIDENCE_FILENAME = "evidence.json"
KINDS = ("legacy", "coverage", "mutation")
RESULTS: dict[str, tuple[str, ...]] = {
    "legacy": ("holds", "contradicts", "unchecked", "broken"),
    "coverage": ("reached", "missed"),  # decided by ds2 on record, from the executed lines
    "mutation": ("killed", "survived", "invalid"),
}
# the results a guard warns about, by kind
FLAGGED: dict[str, dict[str, str]] = {
    "legacy": {"contradicts": "W_LEGACY_CONTRADICTS", "broken": "W_ACT_BROKEN"},
    "coverage": {"missed": "W_ACT_UNREACHED"},
    "mutation": {"survived": "W_ACT_SURVIVED"},
}


class EvidenceRecord(BaseModel):
    key: str
    kind: str
    result: str
    reason: str = ""
    scenarioHash: str = ""  # the scenario the harness ran, echoed
    actHash: str = ""  # the drafted act it performed; "" for a hand-written act
    hit: int | None = None  # coverage: cited lines executed
    lines: int | None = None  # coverage: lines in the cited range
    cases: list[dict[str, Any]] = Field(default_factory=list)  # legacy: each case's own result
    runId: str = ""
    date: str = ""


class EvidenceFile(BaseModel):
    records: list[EvidenceRecord] = Field(default_factory=list)


def evidence_path(output_dir: Path) -> Path:
    return output_dir / STATE_DIRNAME / EVIDENCE_FILENAME


def load_evidence(output_dir: Path) -> EvidenceFile:
    """The run's evidence; empty only when the file is missing. A file that exists but
    is not an evidence store raises ``UnreadableStoreError``: reading it as empty would
    hide every record, and the next append would write over them."""
    path = evidence_path(output_dir)
    if not path.exists():
        return EvidenceFile()
    try:
        return EvidenceFile.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:  # a pydantic ValidationError is a ValueError
        raise UnreadableStoreError.reading(path, exc, store="evidence") from exc


def latest_evidence(store: EvidenceFile) -> dict[tuple[str, str], EvidenceRecord]:
    """Newest record per (key, kind)."""
    latest: dict[tuple[str, str], EvidenceRecord] = {}
    for record in store.records:
        latest[(record.key, record.kind)] = record
    return latest


def append_evidence(output_dir: Path, records: list[EvidenceRecord]) -> None:
    """Append under the workspace lock; atomic rewrite so readers never see partial.
    Raises ``UnreadableStoreError`` (writing nothing) over a store it cannot read."""
    if not records:
        return
    path = evidence_path(output_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(path) + ".lock"):
        store = load_evidence(output_dir)
        store.records.extend(records)
        write_text_atomic(path, store.model_dump_json(indent=1))
