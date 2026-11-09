"""Journal replay, state persistence, atomicity."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from derive_spec_v2.models.state import (
    ChangeStatus,
    ExtractStageState,
    ProposeStageState,
    RunStateDoc,
    StageStatus,
    TargetInput,
)
from derive_spec_v2.state import Journal, StateStore


def make_doc() -> RunStateDoc:
    return RunStateDoc(
        runId="run-1",
        created="2026-10-27T00:00:00+00:00",
        system="shop",
        source="/tmp/shop-legacy",
        outputDir="/tmp/out",
        target=TargetInput(stack="Java 21, Spring Boot 3"),
        propose=ProposeStageState(
            changes=[ChangeStatus(changeId="derive-shop-setup", slug="shop-setup", bootstrap=True)]
        ),
    )


def test_journal_lookup_replays_result(tmp_path: Path) -> None:
    j = Journal(tmp_path / "journal.jsonl")
    assert not j.completed("k1")
    j.append_call("k1", phase="extract", label="shard:1")
    j.append_result("k1", {"rules": []})
    again = Journal(tmp_path / "journal.jsonl")  # re-opened, as on resume
    assert again.completed("k1")
    assert again.lookup("k1") == {"rules": []}


def test_journal_records_failed_call_as_completed_null(tmp_path: Path) -> None:
    j = Journal(tmp_path / "journal.jsonl")
    j.append_call("k2", phase="extract", attempts=3)
    j.append_result("k2", None)  # retries exhausted — a gap, not a re-run
    again = Journal(j.path)
    assert again.completed("k2")
    assert again.lookup("k2") is None


def test_journal_tolerates_torn_last_line(tmp_path: Path) -> None:
    p = tmp_path / "journal.jsonl"
    j = Journal(p)
    j.append_result("k3", {"ok": True})
    with open(p, "a", encoding="utf-8") as handle:
        handle.write('{"type": "resu')  # crash mid-append
    again = Journal(p)
    assert again.lookup("k3") == {"ok": True}


def test_journal_tolerates_a_torn_multibyte_character(tmp_path: Path) -> None:
    p = tmp_path / "journal.jsonl"
    j = Journal(p)
    j.append_result("k3", {"ok": True})
    torn = json.dumps({"type": "result", "key": "k4", "payload": {"name": "Total → tax"}}, ensure_ascii=False)
    encoded = torn.encode("utf-8")
    with open(p, "ab") as handle:  # an append caught half-way through "→"
        handle.write(encoded[: encoded.index("→".encode()) + 1])
    again = Journal(p)  # as on resume: the torn tail never blocks it
    assert again.lookup("k3") == {"ok": True} and not again.completed("k4")
    assert again.stats() == {"calls": 0, "results": 1, "keys": 1}


def test_journal_stats(tmp_path: Path) -> None:
    j = Journal(tmp_path / "journal.jsonl")
    j.append_call("a")
    j.append_call("b")
    j.append_result("a", 1)
    assert j.stats() == {"calls": 2, "results": 1, "keys": 1}


def test_journal_concurrent_appends_do_not_interleave(tmp_path: Path) -> None:
    j = Journal(tmp_path / "journal.jsonl")

    def write(i: int) -> None:
        j.append_result(f"k{i}", {"i": i})

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(write, range(64)))
    with open(j.path, encoding="utf-8") as handle:
        lines = [line for line in handle.read().splitlines() if line]
    assert len(lines) == 64
    assert all(json.loads(line) for line in lines)
    assert len(Journal(j.path)._results) == 64  # noqa: SLF001 — test seam


def test_state_round_trip(tmp_path: Path) -> None:
    store = StateStore(tmp_path)
    doc = make_doc()
    store.save(doc)
    loaded = store.load()
    assert loaded is not None
    assert loaded.runId == "run-1"
    assert loaded.target is not None and loaded.target.stack == "Java 21, Spring Boot 3"
    assert loaded.propose.changes[0].bootstrap is True


def test_state_extract_stage_defaults(tmp_path: Path) -> None:
    store = StateStore(tmp_path)
    doc = make_doc()
    doc.extract = ExtractStageState(status=StageStatus.DONE, mode="lenses", counts={"confirmed": 5})
    store.save(doc)
    loaded = store.load()
    assert loaded is not None
    assert loaded.extract.status is StageStatus.DONE
    assert loaded.extract.counts == {"confirmed": 5}


def test_state_load_missing_returns_none(tmp_path: Path) -> None:
    assert StateStore(tmp_path).load() is None


def test_journal_appends_a_payload_holding_a_lone_surrogate(tmp_path: Path) -> None:
    # json.loads accepts the escape "\ud83d" (half an emoji); utf-8 cannot encode it raw
    payload = {"rules": [{"name": "Emoji cut \ud83d"}], "note": "café"}
    journal = Journal(tmp_path / "journal.jsonl")
    journal.append_result("k1", payload, ok=True)
    journal.append_result("k2", {"note": "café"}, ok=True)
    text = (tmp_path / "journal.jsonl").read_text(encoding="utf-8")  # still valid utf-8
    assert "\\ud83d" in text and '"note": "café"' in text  # only the surrogate line is escaped
    assert Journal(tmp_path / "journal.jsonl").lookup("k1") == payload


def test_an_append_after_a_torn_tail_starts_on_its_own_line(tmp_path: Path) -> None:
    # a run killed mid-append leaves a line with no newline; the next append must not
    # glue its record onto those bytes, or a resume loses it and re-spends the call
    path = tmp_path / "journal.jsonl"
    journal = Journal(path)
    journal.append_result("k1", {"a": 1}, ok=True)
    with open(path, "ab") as handle:
        handle.write(b'{"type": "result", "key": "k2", "pay')  # torn: no closing, no newline
    Journal(path).append_result("k3", {"c": 3}, ok=True)
    reread = Journal(path)
    assert reread.lookup("k1") == {"a": 1} and reread.lookup("k3") == {"c": 3}
    assert not reread.completed("k2")
