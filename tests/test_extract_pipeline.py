"""Stage A orchestration: modes, batches, budgets, resume, read-only guarantee."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import StubRunner

from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import BudgetsConfig, Config
from derive_spec_v2.extract.pipeline import run_extract, snapshot_source
from derive_spec_v2.models.state import RunStateDoc
from derive_spec_v2.state import Journal

COBOL = Path(__file__).parent / "fixtures" / "tiny-cobol"


def make_state(system: str = "tiny-cobol", source: str = str(COBOL)) -> RunStateDoc:
    return RunStateDoc(
        runId="run-1",
        created="2026-10-27T00:00:00+00:00",
        system=system,
        source=source,
        outputDir="/tmp/out",
    )


def card_payload(name: str, source: str, priority: str = "P1", category: str = "Calculation") -> dict:
    return {
        "name": name,
        "category": category,
        "priority": priority,
        "source": source,
        "plainEnglish": f"{name}.",
        "given": "a record",
        "when": "it is processed",
        "then": "the rule applies",
        "confidence": "High",
    }


def confirm_all(call) -> dict:  # noqa: ANN001
    return {
        "verdicts": [
            {"ruleRef": f"{r['source']} | {r['name']}", "verdict": "confirmed", "reason": "cited lines match"}
            for r in [{"source": "x", "name": "y"}]  # placeholder; replaced below
        ]
    }


def scripts_for(cards: list[dict], judges: tuple[bool, bool] = (True, True)) -> dict:
    """Stub scripts: extractors emit the cards; referees confirm them."""
    return {
        "extract_lens": lambda call: {"rules": cards, "coveredAreas": ["all"], "injectionSuspects": []},
        "extract_module": lambda call: {"rules": cards, "coveredAreas": ["all"], "injectionSuspects": []},
        "referee": lambda call: _confirming_verdicts(call),
        "p0_compliance": lambda call: {"p0Justified": judges[0], "faithful": True, "reason": "core"},
        "p0_fidelity": lambda call: {"p0Justified": judges[0], "faithful": judges[1], "reason": "re-derived"},
        "data_objects": lambda call: {
            "dataObjects": [
                {
                    "name": "Employee",
                    "source": "EMPMAST.cpy:2-13",
                    "fields": [{"name": "EMP-ID", "type": "PIC 9(6)"}],
                    "consumedBy": [cards[0]["name"]],
                }
            ]
        },
    }


def _confirming_verdicts(call) -> dict:  # noqa: ANN001
    import re

    refs = re.findall(r"ruleRef: (.+)", call.prompt)
    return {
        "verdicts": [
            {"ruleRef": ref, "verdict": "confirmed", "reason": "cited lines implement it"} for ref in refs
        ]
    }


def test_lens_mode_on_tiny_cobol(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    cards = [
        card_payload("Overtime multiplier", "PAYROLL.cbl:50-58", priority="P0"),
        card_payload("Hours must be 1..80", "PAYROLL.cbl:44-46", category="Validation"),
        card_payload("Deduction cap", "TAXCALC.cbl:20-25"),
    ]
    stub = StubRunner(scripts_for(cards))
    journal = Journal(tmp_path / "journal.jsonl")
    state = make_state()
    outcome = run_extract(
        source=COBOL,
        output_dir=out_dir,
        cfg=Config(),
        runner=stub,
        journal=journal,
        budgets=Budgets(BudgetsConfig()),
        state=state,
    )
    assert outcome.mode == "lenses"
    assert outcome.catalog is not None
    assert len(outcome.catalog.confirmed) == len(cards) * Config().extract.max_rounds * 0 + len(cards)
    # all three cards came through with ids
    ids = [r.ruleId for r in outcome.catalog.confirmed]
    assert len(ids) == len(cards)
    # artifacts written
    result = json.loads((out_dir / "analysis" / "rules_result.json").read_text(encoding="utf-8"))
    assert result["mode"] == "lenses"
    assert result["dataObjects"][0]["name"] == "Employee"
    assert state.extract.status.value == "done"
    assert state.extract.counts["confirmed"] == len(cards)
    # source untouched (read-only orchestrator)
    assert not any(COBOL.rglob("*.json"))
    # P0 panel ran for the P0 rule
    assert stub.calls[0].template == "extract_lens"
    assert any(c.template == "p0_compliance" for c in stub.calls)


def _make_module_tree(root: Path, dirs: int = 3, files_per_dir: int = 15) -> None:
    """A tree big enough NOT to be a tiny estate → module (per-directory) mode."""
    for d in range(dirs):
        for f in range(files_per_dir):
            path = root / f"mod{d}" / f"file{f}.java"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("class M {}\n" * 5, encoding="utf-8")


def test_module_mode_on_synthetic_tree(tmp_path: Path) -> None:
    source = tmp_path / "legacy"
    _make_module_tree(source)
    out_dir = tmp_path / "out"
    cards = [card_payload("Order total", "mod0/file0.java:1-5")]
    stub = StubRunner(scripts_for(cards))
    journal = Journal(tmp_path / "journal.jsonl")
    state = make_state("legacy", str(source))
    outcome = run_extract(
        source=source,
        output_dir=out_dir,
        cfg=Config(),
        runner=stub,
        journal=journal,
        budgets=Budgets(BudgetsConfig()),
        state=state,
    )
    assert outcome.mode == "modules"
    assert any(c.template == "extract_module" for c in stub.calls)
    modules_file = out_dir / "analysis" / "extract-rules.modules.json"
    assert modules_file.is_file()
    shards = json.loads(modules_file.read_text(encoding="utf-8"))
    assert shards and all("files" in s for s in shards)
    assert {s["name"] for s in shards} == {"mod0", "mod1", "mod2"}
    assert state.extract.counts["shards"] == 3


def test_module_mode_all_shards_merged_into_one_catalog(tmp_path: Path) -> None:
    source = tmp_path / "legacy"
    _make_module_tree(source)
    out_dir = tmp_path / "out"
    seen_shards: list[str] = []

    def extractor(call):  # noqa: ANN001
        seen_shards.append(call.label)
        return {
            "rules": [card_payload(f"Rule {call.label}", "mod0/file0.java:1-5")],
            "coveredAreas": [],
            "injectionSuspects": [],
        }

    stub = StubRunner(
        {
            "extract_module": extractor,
            "referee": _confirming_verdicts,
        }
    )
    state = make_state("legacy", str(source))
    outcome = run_extract(
        source=source,
        output_dir=out_dir,
        cfg=Config(),
        runner=stub,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=state,
    )
    assert outcome.catalog is not None
    # every shard was mined (sequential batches, one shared catalog)
    assert len(seen_shards) == 3
    assert len(outcome.catalog.confirmed) == 3


def test_journal_replay_on_second_run(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    cards = [card_payload("Overtime multiplier", "PAYROLL.cbl:50-58")]
    stub = StubRunner(scripts_for(cards))
    journal = Journal(tmp_path / "journal.jsonl")
    run_extract(
        source=COBOL,
        output_dir=out_dir,
        cfg=Config(),
        runner=stub,
        journal=journal,
        budgets=Budgets(BudgetsConfig()),
        state=make_state(),
    )
    calls_after_first = len(stub.calls)
    state2 = make_state()
    run_extract(
        source=COBOL,
        output_dir=out_dir,
        cfg=Config(),
        runner=stub,
        journal=Journal(tmp_path / "journal.jsonl"),  # re-opened: the resume path
        budgets=Budgets(BudgetsConfig()),
        state=state2,
    )
    assert len(stub.calls) == calls_after_first  # pure replay, nothing re-spawned


def test_budget_truncation_records_gaps(tmp_path: Path) -> None:
    source = tmp_path / "legacy"
    _make_module_tree(source, dirs=4, files_per_dir=10)
    out_dir = tmp_path / "out"
    cards = [card_payload("Order total", "mod0/file0.java:1-5")]
    stub = StubRunner(scripts_for(cards))
    journal = Journal(tmp_path / "journal.jsonl")
    cfg = Config.model_validate({"budgets": {"max_calls": 2}})
    state = make_state("legacy", str(source))
    outcome = run_extract(
        source=source,
        output_dir=out_dir,
        cfg=cfg,
        runner=stub,
        journal=journal,
        budgets=Budgets(cfg.budgets),
        state=state,
    )
    assert any(f.code == "W_BUDGET_TRUNCATED" for f in outcome.findings)
    assert outcome.catalog is not None
    assert outcome.catalog.coverage.skippedModules, "remaining shards must be recorded as gaps"
    assert "budget exhausted" in outcome.catalog.coverage.skippedPhases


def test_source_changed_warning_on_resume(tmp_path: Path) -> None:
    source = tmp_path / "src"
    source.mkdir()
    (source / "app.py").write_text("x = 1\n", encoding="utf-8")
    out_dir = tmp_path / "out"
    state = make_state("app", str(source))
    state.sourceSnapshot = snapshot_source(source)  # a previous run recorded this tree
    (source / "new.py").write_text("y = 2\n", encoding="utf-8")  # the tree changed
    stub = StubRunner(scripts_for([card_payload("R", "app.py:1-1")]))
    cfg = Config()
    outcome = run_extract(
        source=source,
        output_dir=out_dir,
        cfg=cfg,
        runner=stub,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(cfg.budgets),
        state=state,
    )
    assert any(f.code == "W_SOURCE_CHANGED" for f in outcome.findings)


def test_zero_shards_finding(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "notes.txt").write_text("nothing", encoding="utf-8")
    outcome = run_extract(
        source=empty,
        output_dir=tmp_path / "out",
        cfg=Config(),
        runner=StubRunner(),
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=make_state("empty", str(empty)),
    )
    assert outcome.catalog is None
    assert any(f.code == "E_NO_SHARDS" for f in outcome.findings)


def test_snapshot_source_is_shape_based(tmp_path: Path) -> None:
    source = tmp_path / "src"
    source.mkdir()
    (source / "a.py").write_text("x = 1\n", encoding="utf-8")
    before = snapshot_source(source)
    assert before.files == 1 and before.loc == 1 and len(before.manifestSha) == 64
    (source / "a.py").write_text("x = 1\n" * 5, encoding="utf-8")  # size changes shape
    after = snapshot_source(source)
    assert after.manifestSha != before.manifestSha
    (source / "b.py").write_text("z = 0\n", encoding="utf-8")
    assert snapshot_source(source).files == 2
