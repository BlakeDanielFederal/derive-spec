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
        # trim-redundant-extraction-checks (D1, D2): one batched verdict per card, no fidelity vote
        "p0_compliance": lambda call: {
            "verdicts": [
                {"ruleRef": ref, "p0Justified": judges[0], "reason": "core"} for ref in call.inputs["rules"]
            ]
        },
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


def test_a_folded_duplicate_leaves_every_later_phase(tmp_path: Path) -> None:
    """13 confirmed rules, consolidation folds rule 2 into rule 1 (both P0): 12
    confirmed, 1 folded, 12 cards, and the panel judges only the kept rule."""
    import re

    out_dir = tmp_path / "out"
    out_dir.mkdir()
    cards = [
        card_payload("Kept P0", "PAYROLL.cbl:1-2", priority="P0"),
        card_payload("Folded P0", "PAYROLL.cbl:3-4", priority="P0"),
        *(card_payload(f"Rule {i}", f"TAXCALC.cbl:{i}-{i}") for i in range(1, 12)),
    ]
    scripts = scripts_for(cards)
    scripts["consolidate"] = lambda call: {"groups": [{"keep": 1, "merge": [2]}]}
    stub = StubRunner(scripts)
    cfg = Config()
    cfg.extract.max_rounds = 1
    outcome = run_extract(
        source=COBOL,
        output_dir=out_dir,
        cfg=cfg,
        runner=stub,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=make_state(),
    )
    assert outcome.catalog is not None
    result = json.loads((out_dir / "analysis" / "rules_result.json").read_text(encoding="utf-8"))
    assert len(result["confirmed"]) == 12 and "Folded P0" not in [r["name"] for r in result["confirmed"]]
    assert [(f["name"], f["into"]) for f in result["folded"]] == [("Folded P0", "Kept P0")]
    business = (out_dir / "analysis" / "BUSINESS_RULES.md").read_text(encoding="utf-8")
    headings = re.findall(r"^### (RULE-\d{3}): (.+)$", business, re.MULTILINE)
    assert len(headings) == 12 and "Folded P0" not in [name for _id, name in headings]
    # the P0 panel judges only the kept rule; the data-objects call never lists the folded one
    judged = [ref for c in stub.calls if c.template == "p0_compliance" for ref in c.inputs["rules"]]
    assert judged == ["PAYROLL.cbl:1-2 | Kept P0"]
    dto = next(c for c in stub.calls if c.template == "data_objects")
    assert "Folded P0" not in dto.inputs["rules"] and len(dto.inputs["rules"]) == 12


def test_a_citation_with_spaces_validates_first_time_and_renders(tmp_path: Path) -> None:
    source = tmp_path / "legacy"
    (source / "Order Entry").mkdir(parents=True)
    (source / "Order Entry" / "Pricing (v2).bas").write_text("x = 1\n" * 20, encoding="utf-8")
    (source / "Main.bas").write_text("y = 2\n" * 5, encoding="utf-8")
    out_dir = tmp_path / "out"
    cards = [card_payload("Discount", "Order Entry/Pricing (v2).bas:3-9"), card_payload("Ok", "Main.bas:1-2")]
    stub = StubRunner(scripts_for(cards))
    cfg = Config()
    cfg.extract.max_rounds = 1
    outcome = run_extract(
        source=source,
        output_dir=out_dir,
        cfg=cfg,
        runner=stub,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=make_state("legacy", str(source)),
    )
    assert "`Order Entry/Pricing (v2).bas`" in stub.calls[0].prompt  # the shard lists the file
    # one attempt per lens: a repair would be a fourth extract_lens spawn
    assert [c.template for c in stub.calls].count("extract_lens") == 3
    assert not any(f.code == "E_SCHEMA" for f in outcome.findings)
    assert outcome.catalog is not None
    assert {r.source for r in outcome.catalog.confirmed} == {
        "Order Entry/Pricing (v2).bas:3-9",
        "Main.bas:1-2",
    }
    business = (out_dir / "analysis" / "BUSINESS_RULES.md").read_text(encoding="utf-8")
    assert "**Source:** `Order Entry/Pricing (v2).bas:3-9`" in business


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


def _tree(root: Path, dir_order: list[str]) -> Path:
    for name in dir_order:  # creation order is what readdir order usually follows
        (root / name / "deep").mkdir(parents=True)
        (root / name / "m.py").write_text(f"{name} = 1\n", encoding="utf-8")
        (root / name / "deep" / "x.py").write_text("x = 2\n", encoding="utf-8")
    (root / "main.py").write_text("main = 0\n", encoding="utf-8")
    return root


def reverse_listing(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """A filesystem that lists every directory in reverse name order."""
    import os

    real_walk = os.walk

    def walk(top, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003, ANN202
        for root, dirs, files in real_walk(top, *args, **kwargs):
            dirs.sort(reverse=True)
            files.sort(reverse=True)
            yield root, dirs, files

    monkeypatch.setattr(os, "walk", walk)


# what `_tree(["alpha", "beta", "gamma"])` hashes as: walked in name order (the
# fingerprint), and in reverse listing order (what the walk recorded before the sort)
SORTED_WALK = [
    "main.py:9",
    "alpha/m.py:10",
    "alpha/deep/x.py:6",
    "beta/m.py:9",
    "beta/deep/x.py:6",
    "gamma/m.py:10",
    "gamma/deep/x.py:6",
]
REVERSE_LISTED_WALK = [
    "main.py:9",
    "gamma/m.py:10",
    "gamma/deep/x.py:6",
    "beta/m.py:9",
    "beta/deep/x.py:6",
    "alpha/m.py:10",
    "alpha/deep/x.py:6",
]


def test_snapshot_source_ignores_directory_listing_order(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from derive_spec_v2.textio import sha256_text

    first = _tree(tmp_path / "one", ["alpha", "beta", "gamma"])
    second = _tree(tmp_path / "two", ["gamma", "alpha", "beta"])
    sha = snapshot_source(first).manifestSha
    assert snapshot_source(second).manifestSha == sha
    reverse_listing(monkeypatch)
    assert snapshot_source(first).manifestSha == sha
    # a tree whose walk was already sorted keeps the fingerprint it always had:
    # top-down, root files first, then each directory in name order
    assert sha == sha256_text("\n".join(SORTED_WALK))


def test_snapshot_source_keeps_the_listing_order_fingerprint_when_it_differs(
    tmp_path: Path, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    from derive_spec_v2.textio import sha256_text

    tree = _tree(tmp_path / "one", ["alpha", "beta", "gamma"])
    reverse_listing(monkeypatch)
    snapshot = snapshot_source(tree)
    assert snapshot.manifestSha == sha256_text("\n".join(SORTED_WALK))
    # exactly what the walk recorded before the sort (D29)
    assert snapshot.legacyManifestSha == sha256_text("\n".join(REVERSE_LISTED_WALK))
    # a flat tree lists the same either way: nothing extra is recorded
    assert snapshot_source(COBOL).legacyManifestSha == ""


def test_an_old_style_run_resumed_over_the_unchanged_tree_does_not_warn(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import shutil

    from test_e2e_stub import make_full_stub
    from typer.testing import CliRunner

    from derive_spec_v2.cli import app
    from derive_spec_v2.state import StateStore

    source = tmp_path / "tiny-cobol"
    shutil.copytree(COBOL, source)
    for name in ("alpha", "beta"):  # two directories, so the listing order matters
        (source / name).mkdir()
        (source / name / f"{name.upper()}.cbl").write_text(
            "       IDENTIFICATION DIVISION.\n", encoding="utf-8"
        )
    reverse_listing(monkeypatch)
    output = tmp_path / "out"
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: make_full_stub())
    cli = CliRunner()
    args = ["extract", str(source), "--output", str(output), "-r", "claude", "--json"]
    assert cli.invoke(app, args).exit_code == 0
    store = StateStore(output)
    state = store.load()
    assert state is not None and state.sourceSnapshot.legacyManifestSha
    # the run as a pre-sort version recorded it: the listing-order sha only
    old_style = state.sourceSnapshot.model_copy(
        update={"manifestSha": state.sourceSnapshot.legacyManifestSha, "legacyManifestSha": ""}
    )
    state.sourceSnapshot = old_style
    store.save(state)

    resumed = cli.invoke(app, [*args, "--resume"])
    assert resumed.exit_code == 0, resumed.output
    assert "W_SOURCE_CHANGED" not in [f["code"] for f in json.loads(resumed.output)["findings"]]
    assert store.load().sourceSnapshot == old_style  # type: ignore[union-attr]


def test_the_run_start_fingerprint_is_kept_and_every_resume_warns(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import shutil

    from test_e2e_stub import make_full_stub
    from typer.testing import CliRunner

    from derive_spec_v2.cli import app
    from derive_spec_v2.state import StateStore

    source = tmp_path / "tiny-cobol"
    shutil.copytree(COBOL, source)
    output = tmp_path / "out"
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: make_full_stub())
    cli = CliRunner()
    first = cli.invoke(app, ["extract", str(source), "--output", str(output), "-r", "claude", "--json"])
    assert first.exit_code == 0, first.output
    assert not [f for f in json.loads(first.output)["findings"] if f["code"] == "W_SOURCE_CHANGED"]
    start = StateStore(output).load().sourceSnapshot  # type: ignore[union-attr]
    assert start.manifestSha == snapshot_source(source).manifestSha

    with (source / "PAYROLL.cbl").open("a", encoding="utf-8") as handle:
        handle.write("      * an edit after the run started\n")
    for _ in range(2):
        resumed = cli.invoke(
            app, ["extract", str(source), "--output", str(output), "-r", "claude", "--resume", "--json"]
        )
        codes = [f["code"] for f in json.loads(resumed.output)["findings"]]
        assert "W_SOURCE_CHANGED" in codes, resumed.output
        kept = StateStore(output).load().sourceSnapshot  # type: ignore[union-attr]
        assert kept.manifestSha == start.manifestSha and kept.files == start.files


def test_run_totals_count_replayed_calls_and_their_cost(tmp_path: Path) -> None:
    """8 calls journaled, an outage halts the 9th; the resume replays the 8 and
    makes 2: the totals say 10 calls and the summed journaled cost, while the
    resume's budgets count only its own 2 (budgets limit new spending)."""
    import pytest

    from derive_spec_v2.runner import RunnerResult, RunnerUnavailable

    out_dir = tmp_path / "out"
    cards = [
        card_payload("Rule A", "PAYROLL.cbl:1-2", priority="P0"),
        card_payload("Rule B", "PAYROLL.cbl:3-4", priority="P0"),
        card_payload("Rule C", "TAXCALC.cbl:1-2"),
    ]
    costs = {
        "extract_lens": 0.1,
        "referee": 0.2,
        "p0_compliance": 0.3,
        "p0_fidelity": 0.3,
        "data_objects": 0.4,
    }

    def costed(scripts: dict, *, down: bool) -> dict:
        def wrap(template: str, handler):  # noqa: ANN001, ANN202
            def reply(call):  # noqa: ANN001, ANN202
                if down and template == "p0_fidelity" and "Rule B" in call.inputs["rule"]:
                    return RunnerResult(1, "", "API Error: 429 session limit", 0.0, cost_usd=0.0)
                return RunnerResult(0, json.dumps(handler(call)), "", 0.0, cost_usd=costs[template])

            return reply

        return {template: wrap(template, handler) for template, handler in scripts.items()}

    cfg = Config()
    cfg.extract.max_rounds = 1
    cfg.extract.referee_batch_size = 2  # 3 lens + 2 referee + 1 compliance batch + A's fidelity = 7
    state = make_state()
    journal_path = tmp_path / "journal.jsonl"
    with pytest.raises(RunnerUnavailable):
        run_extract(
            source=COBOL,
            output_dir=out_dir,
            cfg=cfg,
            runner=StubRunner(costed(scripts_for(cards), down=True)),
            journal=Journal(journal_path),
            budgets=Budgets(BudgetsConfig()),
            state=state,
        )
    assert Journal(journal_path).stats()["results"] == 7

    healthy = StubRunner(costed(scripts_for(cards), down=False))
    budgets = Budgets(BudgetsConfig())
    outcome = run_extract(
        source=COBOL,
        output_dir=out_dir,
        cfg=cfg,
        runner=healthy,
        journal=Journal(journal_path),
        budgets=budgets,
        state=state,
    )
    assert [c.template for c in healthy.calls] == ["p0_fidelity", "data_objects"]
    assert budgets.calls == 2 and round(budgets.cost_usd, 4) == 0.7

    results = [json.loads(line) for line in journal_path.read_text(encoding="utf-8").splitlines()]
    results = [r for r in results if r["type"] == "result"]
    assert len(results) == 9
    journaled_cost = round(sum(r["cost_usd"] for r in results), 4)
    assert journaled_cost == 2.0
    assert outcome.catalog is not None and outcome.catalog.progress is not None
    assert outcome.catalog.progress.calls == 9 and outcome.catalog.stats.calls == 9
    assert outcome.catalog.progress.costUsd == journaled_cost
    on_disk = json.loads((out_dir / "analysis" / "rules_result.json").read_text(encoding="utf-8"))
    assert on_disk["progress"]["calls"] == 9 and on_disk["stats"]["calls"] == 9
