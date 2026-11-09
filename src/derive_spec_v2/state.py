"""Run state and the call journal — resume correctness for every stage.

Two layers:

- ``StateStore`` — ``<out>/.derive-spec/state.json``: stage statuses, change
  gates, target inputs, source snapshot. Atomic writes under a file lock.
- ``Journal`` — ``<out>/.derive-spec/journal.jsonl``: one ``call`` line and one
  ``result`` line per keyed runner call, plus ``stage`` markers. ``lookup(key)``
  replays a completed call's payload; a recorded ``null`` payload means the call
  exhausted its retries and must NOT be re-run on resume (it is a coverage gap).
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from filelock import FileLock

from derive_spec_v2.models.state import RunStateDoc
from derive_spec_v2.textio import write_text_atomic

STATE_DIRNAME = ".derive-spec"
STATE_FILENAME = "state.json"
JOURNAL_FILENAME = "journal.jsonl"


def state_dir(output_dir: Path) -> Path:
    return output_dir / STATE_DIRNAME


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _spent(record: dict[str, Any]) -> tuple[int, float]:
    """A result line's (attempts, cost_usd); a hand-edited value never blocks a resume."""
    try:
        return int(record.get("attempts") or 1), float(record.get("cost_usd") or 0.0)
    except (TypeError, ValueError):
        return 1, 0.0


class Journal:
    """Append-only record of runner calls; keyed replay for resume."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._results: dict[str, Any] = {}
        self._prior: dict[str, tuple[int, float]] = {}  # results earlier invocations journaled
        self._exists = path.exists()
        if self._exists:
            # decoded with replacement: an append caught mid-character never blocks a resume
            with open(path, encoding="utf-8", errors="replace") as handle:
                for line in handle:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        record = json.loads(line)
                    except ValueError:
                        continue  # a torn last line never blocks a resume
                    if record.get("type") == "result":
                        key = record.get("key", "")
                        self._results[key] = record.get("payload")
                        self._prior[key] = _spent(record)

    def lookup(self, key: str) -> Any:
        """The payload for a completed call, or None if it never completed.

        Use ``completed(key)`` to tell a replayed payload from an absent call.
        """
        return self._results.get(key)

    def completed(self, key: str) -> bool:
        return key in self._results

    def prior_result(self, key: str) -> tuple[int, float] | None:
        """(attempts, cost_usd) of a result an EARLIER invocation journaled — what a
        replay adds to the run's totals — or None (absent, or journaled by this one)."""
        return self._prior.get(key)

    def append(self, record: dict[str, Any]) -> None:
        record = {**record, "at": _now()}
        line = json.dumps(record, ensure_ascii=False)
        try:
            line.encode("utf-8")
        except UnicodeEncodeError:
            # a lone surrogate (a reply's "\\ud83d" escape, half an emoji) has no utf-8
            # form: escape the whole line instead, so every validated reply is journaled
            # and replays as the same string
            line = json.dumps(record, ensure_ascii=True)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with FileLock(str(self.path) + ".lock"):
            # a run killed mid-append leaves a torn line with no newline: start on a fresh
            # line, so this record is never glued onto those bytes and lost on the next read
            torn_tail = False
            if self.path.is_file() and self.path.stat().st_size:
                with open(self.path, "rb") as tail:
                    tail.seek(-1, os.SEEK_END)
                    torn_tail = tail.read(1) != b"\n"
            with open(self.path, "a", encoding="utf-8") as handle:
                handle.write(("\n" if torn_tail else "") + line + "\n")
                handle.flush()

    def append_call(self, key: str, **meta: Any) -> None:
        self.append({"type": "call", "key": key, **meta})

    def append_result(self, key: str, payload: Any, **meta: Any) -> None:
        self.append({"type": "result", "key": key, "payload": payload, **meta})
        self._results[key] = payload

    def append_stage(self, stage: str, status: str, **meta: Any) -> None:
        self.append({"type": "stage", "stage": stage, "status": status, **meta})

    def stats(self) -> dict[str, int]:
        calls = results = 0
        if self.path.exists():
            with open(self.path, encoding="utf-8", errors="replace") as handle:
                for line in handle:
                    try:
                        record = json.loads(line)
                    except ValueError:
                        continue
                    if record.get("type") == "call":
                        calls += 1
                    elif record.get("type") == "result":
                        results += 1
        return {"calls": calls, "results": results, "keys": len(self._results)}


class StateStore:
    """state.json — load/save with atomic writes under a lock."""

    def __init__(self, output_dir: Path) -> None:
        self.path = state_dir(output_dir) / STATE_FILENAME
        self.lock = FileLock(str(self.path) + ".lock")

    def load(self) -> RunStateDoc | None:
        if not self.path.exists():
            return None
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except ValueError:
            return None
        return RunStateDoc.model_validate(data)

    def save(self, doc: RunStateDoc) -> None:
        with self.lock:
            write_text_atomic(self.path, doc.model_dump_json(indent=1))
