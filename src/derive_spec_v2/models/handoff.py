"""The run-to-target link: the run's handoff record and the target's pointer.

``<run>/.derive-spec/handoff.json`` is the run's record of what it handed over
(the baseline a later reconciliation compares against): target, run id, every
exported change with a sha256 per file, the schema and openspec versions, the
tools. It only ever grows. Its existence freezes the run: exported change
directories are never rewritten and ``--force`` restarts are refused.

``<target>/.derive-spec/run.json`` points back at the run (run path, run id,
legacy source root). It is machine-local, so handoff gitignores it; no
committed target file carries those paths.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from derive_spec_v2.findings import Finding, error
from derive_spec_v2.state import STATE_DIRNAME, STATE_FILENAME, StateStore

HANDOFF_FILENAME = "handoff.json"
POINTER_FILENAME = "run.json"


class HandoffExport(BaseModel):
    """One change copied into the target, as it was written there."""

    changeId: str
    at: str
    files: dict[str, str] = Field(default_factory=dict)  # change-relative path → sha256
    # found already in the target (copied in by hand) and adopted: only its
    # .openspec.yaml schema line was written; the run copy is still the baseline
    adopted: bool = False


class HandoffEvent(BaseModel):
    """One ``ds2 handoff`` invocation."""

    at: str
    exported: list[str] = Field(default_factory=list)
    adopted: list[str] = Field(default_factory=list)
    kept: list[str] = Field(default_factory=list)
    unexported: list[str] = Field(default_factory=list)
    tools: str = ""
    openspecVersion: str = ""


class HandoffRecord(BaseModel):
    runId: str
    target: str
    schemaName: str = ""
    schemaVersion: int = 0
    openspecVersion: str = ""
    tools: str = ""
    at: str = ""
    exports: list[HandoffExport] = Field(default_factory=list)
    # target-relative path → sha256 of the copy handoff last wrote there (index,
    # architecture, schema, harness) — "unedited" means it still matches
    files: dict[str, str] = Field(default_factory=dict)
    history: list[HandoffEvent] = Field(default_factory=list)

    def exported_ids(self) -> list[str]:
        return [export.changeId for export in self.exports]


class RunPointer(BaseModel):
    runId: str
    run: str
    legacyRoot: str = ""
    legacyCommit: str = ""  # the legacy repo's HEAD at run start; citations resolve against it (D9)


def record_path(run_dir: Path) -> Path:
    return run_dir / STATE_DIRNAME / HANDOFF_FILENAME


def pointer_path(target: Path) -> Path:
    return target / STATE_DIRNAME / POINTER_FILENAME


def is_handed_off(run_dir: Path) -> bool:
    return record_path(run_dir).is_file()


def load_record(run_dir: Path) -> HandoffRecord | None:
    """The run's handoff record; None when the run was never handed off.

    Raises ValueError when the record exists but does not parse — a frozen run
    with an unreadable record must not silently thaw.
    """
    path = record_path(run_dir)
    if not path.is_file():
        return None
    return HandoffRecord.model_validate_json(path.read_text(encoding="utf-8"))


def exported_change_ids(run_dir: Path) -> set[str]:
    """Change ids the run handed off (empty for a run never handed off).

    Raises ValueError for an unreadable record: the freeze never silently thaws.
    """
    record = load_record(run_dir)
    return set(record.exported_ids()) if record else set()


def read_pointer(target: Path) -> RunPointer | None:
    """The target's pointer; None when absent. Raises ValueError when unreadable."""
    path = pointer_path(target)
    if not path.is_file():
        return None
    return RunPointer.model_validate_json(path.read_text(encoding="utf-8"))


def resolve_run_dir(path: Path) -> tuple[Path | None, list[Finding]]:
    """A run directory as given; a handed-off target resolved to its linked run.

    A directory with neither run state nor a pointer is returned unchanged (the
    caller's run loading reports it). A pointer whose run is gone, or holds a
    different run, is ``E_CONFIG``.
    """
    if (path / STATE_DIRNAME / STATE_FILENAME).is_file():
        return path, []
    where = pointer_path(path)
    try:
        pointer = read_pointer(path)
    except (OSError, ValueError) as exc:
        return None, [error("E_CONFIG", f"unreadable handoff pointer: {exc}", where=str(where))]
    if pointer is None:
        return path, []
    run = Path(pointer.run)
    state = StateStore(run).load() if (run / STATE_DIRNAME / STATE_FILENAME).is_file() else None
    if state is None:
        return None, [
            error(
                "E_CONFIG",
                f"the linked run {run} holds no run state (moved or deleted?); "
                f"hand off again from the run's current location to refresh the pointer",
                where=str(where),
            )
        ]
    if state.runId != pointer.runId:
        return None, [
            error(
                "E_CONFIG",
                f"the pointer names run {pointer.runId} but {run} holds run {state.runId}",
                where=str(where),
            )
        ]
    return run, []
