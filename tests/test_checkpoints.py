"""Extraction checkpoints: the catalog written after every barrier, mid-run.

Partial checkpoints carry no ids and no rendered cards; the stage flips to
`running`; completion assigns ids once; id-keyed consumers refuse a checkpoint;
status and report render it as partial; a stale checkpoint never steers a run.
"""

from __future__ import annotations

import json
from pathlib import Path

from conftest import StubRunner
from test_extract_pipeline import COBOL, _confirming_verdicts, card_payload, make_state, scripts_for
from typer.testing import CliRunner

from derive_spec_v2.budgets import Budgets
from derive_spec_v2.cli import app
from derive_spec_v2.config import BudgetsConfig, Config
from derive_spec_v2.extract.pipeline import run_extract
from derive_spec_v2.models.rules import RuleCatalog
from derive_spec_v2.models.state import StageStatus
from derive_spec_v2.state import Journal, StateStore
from derive_spec_v2.textio import write_text_atomic

# ---------------------------------------------------------------------------
# helpers


def _observing(scripts: dict, out_dir: Path, seen: list[dict]) -> dict:
    """Wrap stub handlers so each runner call records what a reader would see
    on disk at that moment: the checkpoint (if any) and the stage status."""

    def wrap(template: str, handler):  # noqa: ANN001
        def observe(call):  # noqa: ANN001
            path = out_dir / "analysis" / "rules_result.json"
            snapshot = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
            state = StateStore(out_dir).load()
            seen.append(
                {
                    "template": template,
                    "checkpoint": snapshot,
                    "status": state.extract.status.value if state else None,
                    "rendered": (out_dir / "analysis" / "BUSINESS_RULES.md").is_file(),
                    "analysis": sorted(p.name for p in (out_dir / "analysis").glob("*") if p.is_file()),
                }
            )
            return handler(call)

        return observe

    return {template: wrap(template, handler) for template, handler in scripts.items()}


def make_partial_run(parent: Path, *, phase: str = "p0-panel") -> Path:
    """A run directory frozen mid-extraction: state says running, the catalog is
    a checkpoint with two confirmed rules (no ids) and one pending candidate."""
    run = parent / "tiny-cobol"
    analysis = run / "analysis"
    analysis.mkdir(parents=True)
    state = {
        "runId": "run-partial",
        "created": "2026-11-04T05:00:00+00:00",
        "system": "tiny-cobol",
        "source": str(COBOL),
        "outputDir": str(run),
        "extract": {"status": "running"},
    }
    write_text_atomic(run / ".derive-spec" / "state.json", json.dumps(state))

    def card(name: str, source: str) -> dict:
        return card_payload(name, source) | {"ruleId": None}

    checkpoint = {
        "system": "tiny-cobol",
        "mode": "lenses",
        "rounds": 1,
        "confirmed": [
            card("Overtime multiplier", "PAYROLL.cbl:50-58"),
            card("Hours must be 1..80", "PAYROLL.cbl:44-46"),
        ],
        "pending": [card("Deduction cap", "TAXCALC.cbl:20-25")],
        "partial": True,
        "progress": {
            "phase": phase,
            "round": 1,
            "shardsDone": 5,
            "shardsTotal": 5,
            "candidates": 3,
            "confirmed": 2,
            "rejected": 0,
            "unverified": 0,
            "p0Judged": 0,
            "p0Total": 1,
            "minedFiles": ["PAYROLL.cbl", "TAXCALC.cbl"],
            "calls": 7,
            "costUsd": 1.25,
            "updatedAt": "2026-11-04T05:10:00+00:00",
        },
    }
    write_text_atomic(analysis / "rules_result.json", json.dumps(checkpoint))
    return run


# ---------------------------------------------------------------------------
# the model


def test_old_catalogs_validate_as_complete_and_partial_round_trips() -> None:
    old = RuleCatalog.model_validate({"system": "s", "mode": "lenses", "confirmed": []})
    assert old.partial is False and old.progress is None and old.pending == []

    partial = RuleCatalog.model_validate(
        {
            "system": "s",
            "mode": "modules",
            "partial": True,
            "progress": {"phase": "refereeing", "confirmed": 2, "minedFiles": ["a.py"]},
            "pending": [card_payload("Pending", "a.py:1-2")],
        }
    )
    again = RuleCatalog.model_validate_json(partial.model_dump_json(by_alias=True))
    assert again.partial and again.progress is not None
    assert again.progress.phase == "refereeing" and again.progress.minedFiles == ["a.py"]
    assert again.pending[0].name == "Pending"


# ---------------------------------------------------------------------------
# the stage writes checkpoints


def test_checkpoints_at_barriers_without_ids_then_final_with_ids(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    cards = [
        card_payload("Overtime multiplier", "PAYROLL.cbl:50-58", priority="P0"),
        card_payload("Hours must be 1..80", "PAYROLL.cbl:44-46", category="Validation"),
        card_payload("Deduction cap", "TAXCALC.cbl:20-25"),
    ]
    seen: list[dict] = []
    stub = StubRunner(_observing(scripts_for(cards), out_dir, seen))
    state = make_state()
    outcome = run_extract(
        source=COBOL,
        output_dir=out_dir,
        cfg=Config(),
        runner=stub,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=state,
    )

    # before the first barrier (round-1 lens calls) nothing is on disk yet
    first_lens = next(s for s in seen if s["template"] == "extract_lens")
    assert first_lens["checkpoint"] is None and first_lens["status"] in (None, "pending")

    # the referee sees the mining checkpoint: partial, no ids, candidates pending, nothing rendered
    referee = next(s for s in seen if s["template"] == "referee")
    checkpoint = referee["checkpoint"]
    assert checkpoint is not None and checkpoint["partial"] is True
    assert checkpoint["progress"]["phase"] == "mining" and checkpoint["progress"]["round"] == 1
    assert checkpoint["confirmed"] == [] and len(checkpoint["pending"]) == len(cards)
    assert all(rule["ruleId"] is None for rule in checkpoint["pending"])
    assert checkpoint["progress"]["candidates"] == len(cards)
    assert referee["status"] == "running" and referee["rendered"] is False

    # the panel sees refereed rules — still no ids — and knows its own phase
    judge = next(s for s in seen if s["template"] == "p0_compliance")
    panel = judge["checkpoint"]
    assert panel["progress"]["phase"] == "p0-panel"
    assert panel["progress"]["confirmed"] == len(cards) and panel["pending"] == []
    assert panel["progress"]["p0Total"] == 1 and panel["progress"]["p0Judged"] == 0
    assert all(rule["ruleId"] is None for rule in panel["confirmed"])
    assert judge["rendered"] is False

    dto = next(s for s in seen if s["template"] == "data_objects")
    assert dto["checkpoint"]["progress"]["phase"] == "data-objects"
    assert dto["checkpoint"]["progress"]["p0Judged"] == 1

    # completion: partial false, ids once in renderer order, progress done, cards rendered
    final = json.loads((out_dir / "analysis" / "rules_result.json").read_text(encoding="utf-8"))
    assert final["partial"] is False and final["pending"] == []
    assert [r["ruleId"] for r in final["confirmed"]] == ["RULE-001", "RULE-002", "RULE-003"]
    assert final["progress"]["phase"] == "done"
    assert set(final["progress"]["minedFiles"]) >= {"PAYROLL.cbl", "TAXCALC.cbl"}
    assert (out_dir / "analysis" / "BUSINESS_RULES.md").is_file()
    assert outcome.catalog is not None and state.extract.status.value == "done"
    # every checkpoint a call saw was a complete JSON document (atomic writes)
    assert all(s["checkpoint"] is None or "system" in s["checkpoint"] for s in seen)


STALE = ("BUSINESS_RULES.md", "DATA_OBJECTS.md", "extract-rules.modules.json")


def _seed_stale(out_dir: Path) -> None:
    """An earlier run's finished outputs: cards with ids and a modules file."""
    for name in STALE:
        write_text_atomic(out_dir / "analysis" / name, "### RULE-001: GHOST RULE FROM A DEAD RUN\n")


def test_a_fresh_extraction_removes_an_earlier_runs_cards_before_its_first_checkpoint(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    _seed_stale(out_dir)
    seen: list[dict] = []
    cards = [card_payload("Overtime multiplier", "PAYROLL.cbl:50-58")]
    run_extract(
        source=COBOL,
        output_dir=out_dir,
        cfg=Config(),
        runner=StubRunner(_observing(scripts_for(cards), out_dir, seen)),
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=make_state(),
    )
    # the first lens call runs before the first checkpoint; the referee sees it
    for template in ("extract_lens", "referee"):
        observed = next(s for s in seen if s["template"] == template)
        assert not set(STALE) & set(observed["analysis"]), observed
    assert next(s for s in seen if s["template"] == "referee")["checkpoint"]["partial"] is True
    business = (out_dir / "analysis" / "BUSINESS_RULES.md").read_text(encoding="utf-8")
    assert "GHOST RULE" not in business and "Overtime multiplier" in business
    assert not (out_dir / "analysis" / "extract-rules.modules.json").exists()  # lens mode writes none


def test_re_extracting_a_done_stage_keeps_its_cards_until_completion(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    _seed_stale(out_dir)
    seen: list[dict] = []
    state = make_state()
    state.extract.status = StageStatus.DONE
    run_extract(
        source=COBOL,
        output_dir=out_dir,
        cfg=Config(),
        runner=StubRunner(_observing(scripts_for([card_payload("R", "PAYROLL.cbl:1-2")]), out_dir, seen)),
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=state,
    )
    first = next(s for s in seen if s["template"] == "extract_lens")
    assert set(STALE) <= set(first["analysis"])


def test_module_mode_checkpoints_mined_files_per_completed_shard(tmp_path: Path) -> None:
    source = tmp_path / "legacy"
    for d in range(3):
        for f in range(15):
            path = source / f"mod{d}" / f"file{f}.java"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("class M {}\n" * 5, encoding="utf-8")
    out_dir = tmp_path / "out"
    seen: list[dict] = []
    cards = [card_payload("Order total", "mod0/file0.java:1-5")]
    stub = StubRunner(_observing(scripts_for(cards), out_dir, seen))
    cfg = Config.model_validate({"extract": {"batch_size": 1}})  # one shard per barrier
    run_extract(
        source=source,
        output_dir=out_dir,
        cfg=cfg,
        runner=stub,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=make_state("legacy", str(source)),
    )
    # the second shard's extractor sees the first shard's files mined, not its own
    second = [s for s in seen if s["template"] == "extract_module"][1]["checkpoint"]
    assert second is not None and second["progress"]["shardsDone"] == 1
    assert second["progress"]["shardsTotal"] == 3
    mined = set(second["progress"]["minedFiles"])
    assert mined and all(path.startswith("mod0/") for path in mined)


def test_stale_checkpoint_never_steers_a_run(tmp_path: Path) -> None:
    """The pipeline only writes rules_result.json; a stale checkpoint on disk is
    simply overwritten — nothing from it survives into the real catalog."""
    out_dir = tmp_path / "out"
    stale = RuleCatalog.model_validate(
        {
            "system": "tiny-cobol",
            "mode": "lenses",
            "partial": True,
            "confirmed": [card_payload("GHOST RULE FROM A DEAD RUN", "PAYROLL.cbl:1-2")],
            "progress": {"phase": "refereeing"},
        }
    )
    write_text_atomic(out_dir / "analysis" / "rules_result.json", stale.model_dump_json(by_alias=True))
    cards = [card_payload("Overtime multiplier", "PAYROLL.cbl:50-58")]
    run_extract(
        source=COBOL,
        output_dir=out_dir,
        cfg=Config(),
        runner=StubRunner(scripts_for(cards)),
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=make_state(),
    )
    final = json.loads((out_dir / "analysis" / "rules_result.json").read_text(encoding="utf-8"))
    assert final["partial"] is False
    assert [r["name"] for r in final["confirmed"]] == ["Overtime multiplier"]


def test_resume_replays_and_the_catalog_matches(tmp_path: Path) -> None:
    """Checkpoints add writes, never reads: a resumed run re-spawns nothing and
    ends with the same ids as the first."""
    out_dir = tmp_path / "out"
    cards = [
        card_payload("Overtime multiplier", "PAYROLL.cbl:50-58"),
        card_payload("Cap", "TAXCALC.cbl:20-25"),
    ]
    stub = StubRunner(scripts_for(cards))
    run_extract(
        source=COBOL,
        output_dir=out_dir,
        cfg=Config(),
        runner=stub,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=make_state(),
    )
    first = (out_dir / "analysis" / "rules_result.json").read_text(encoding="utf-8")
    calls = len(stub.calls)
    run_extract(
        source=COBOL,
        output_dir=out_dir,
        cfg=Config(),
        runner=stub,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=make_state(),
    )
    assert len(stub.calls) == calls
    second = json.loads((out_dir / "analysis" / "rules_result.json").read_text(encoding="utf-8"))
    assert [r["ruleId"] for r in second["confirmed"]] == [r["ruleId"] for r in json.loads(first)["confirmed"]]


# ---------------------------------------------------------------------------
# consumers


def test_group_packet_parity_refuse_a_partial_catalog(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = make_partial_run(tmp_path)
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: StubRunner(scripts_for([])))
    cli = CliRunner()

    grouped = cli.invoke(app, ["group", str(run), "--resume", "--json"])
    assert grouped.exit_code == 2, grouped.output
    findings = json.loads(grouped.output)["findings"]
    assert any(f["code"] == "E_EXTRACT_PARTIAL" and "p0-panel" in f["message"] for f in findings)
    assert not (run / "analysis" / "GROUPINGS.json").exists()

    # packet and parity need groupings to get as far as the catalog check
    write_text_atomic(
        run / "analysis" / "GROUPINGS.json", json.dumps({"groups": [], "verification": {"ok": True}})
    )
    packet = cli.invoke(app, ["packet", "build", str(run), "--json"])
    assert packet.exit_code == 2, packet.output
    assert any(f["code"] == "E_EXTRACT_PARTIAL" for f in json.loads(packet.output)["findings"])
    assert not (run / "DISPOSITION_PACKET.md").exists()

    parity = cli.invoke(app, ["parity", "prepare", str(run), "--json"])
    assert parity.exit_code == 2, parity.output
    assert any(f["code"] == "E_EXTRACT_PARTIAL" for f in json.loads(parity.output)["findings"])
    assert not (run / "openspec" / "INDEX.md").exists()


def test_status_and_report_render_a_partial_catalog(tmp_path: Path) -> None:
    run = make_partial_run(tmp_path, phase="refereeing")
    cli = CliRunner()

    status = cli.invoke(app, ["status", str(run), "--json"])
    assert status.exit_code == 0, status.output
    payload = json.loads(status.output)
    assert payload["stages"]["extract"] == "running"
    progress = payload["progress"]
    assert progress["partial"] is True and progress["phase"] == "refereeing"
    assert (progress["candidates"], progress["confirmed"], progress["rejected"]) == (3, 2, 0)
    assert progress["minedFiles"] == 2

    report = cli.invoke(app, ["report", str(run)])
    assert report.exit_code == 0, report.output
    text = (run / "PIPELINE_REPORT.md").read_text(encoding="utf-8")
    assert "## Extraction — partial (phase `refereeing`" in text
    assert "confirmed: **2**" in text and "mined files: 2" in text and "RULE-" not in text


def test_stage_commands_remember_the_source(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """`ds2 group <out>` without a config file used to fail for want of a
    source; the run's state knows it."""
    run = make_partial_run(tmp_path)
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: StubRunner(scripts_for([])))
    result = CliRunner().invoke(app, ["group", str(run), "--resume", "--json"])
    assert "no source repository" not in result.output
    assert any(f["code"] == "E_EXTRACT_PARTIAL" for f in json.loads(result.output)["findings"])


def test_confirming_verdicts_helper_is_reused() -> None:
    """Guard the import this module leans on (the shared referee stub)."""
    assert callable(_confirming_verdicts)


def test_redrafting_over_a_checkpoint_is_refused(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """6.8: `propose --only <slug> --redraft` over a partial catalog beside an earlier
    GROUPINGS.json: E_EXTRACT_PARTIAL before --redraft removes anything, no runner call."""
    run = make_partial_run(tmp_path)
    groupings = {
        "groups": [
            {
                "name": "Payroll guards",
                "slug": "payroll-guards",
                "capability": "payroll/guards",
                "ruleIds": ["RULE-001", "RULE-002"],
            }
        ],
        "verification": {"ok": True},
    }
    write_text_atomic(run / "analysis" / "GROUPINGS.json", json.dumps(groupings))
    change = run / "openspec" / "changes" / "derive-payroll-guards"
    write_text_atomic(change / "proposal.md", "# Proposal\n")
    state_before = (run / ".derive-spec" / "state.json").read_bytes()
    stub = StubRunner(scripts_for([]))
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: stub)

    result = CliRunner().invoke(app, ["propose", str(run), "--only", "payroll-guards", "--redraft", "--json"])
    assert result.exit_code == 2, result.output
    assert any(f["code"] == "E_EXTRACT_PARTIAL" for f in json.loads(result.output)["findings"])
    assert stub.calls == []
    assert (change / "proposal.md").read_text(encoding="utf-8") == "# Proposal\n"
    assert (run / ".derive-spec" / "state.json").read_bytes() == state_before
    assert not (run / "openspec" / "config.yaml").exists()
