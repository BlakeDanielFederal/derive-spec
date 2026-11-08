"""The parity stage: skeletons, harness write-once, verdicts, order, status, CLI."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

from typer.testing import CliRunner

from derive_spec_v2.cli import app
from derive_spec_v2.findings import CODES
from derive_spec_v2.models.disposition import store_path
from derive_spec_v2.models.parity import parity_path
from derive_spec_v2.parity import load_run, parity_status, prepare, record_verdicts
from derive_spec_v2.reconcile import scenario_hash
from derive_spec_v2.textio import write_text_atomic


def make_run_dir(parent: Path, name: str) -> Path:
    """A completed run: bootstrap change (RULE-001) + capability change (RULE-002),
    one data object consumed by RULE-001, groupings that partition both rules."""
    run = parent / name
    analysis = run / "analysis"
    state_dir = run / ".derive-spec"
    analysis.mkdir(parents=True)
    state_dir.mkdir(parents=True)

    def rule(rid: str, name: str, source: str) -> dict:
        return {
            "name": name,
            "category": "Validation",
            "priority": "P1",
            "source": source,
            "plainEnglish": "p",
            "given": "g",
            "when": "w",
            "then": "t",
            "confidence": "High",
            "ruleId": rid,
        }

    catalog = {
        "system": "estate",
        "mode": "modules",
        "confirmed": [
            rule("RULE-001", "Rule one", "modA/core.py:1-2"),
            rule("RULE-002", "Rule two", "modA/util.py:1-2"),
        ],
        "dataObjects": [
            {
                "name": "Employee",
                "source": "modA/Employee.py:1-9",
                "fields": [{"name": "id", "type": "int"}, {"name": "name", "type": "str"}],
                "consumedBy": ["Rule one"],
            }
        ],
    }
    write_text_atomic(analysis / "rules_result.json", json.dumps(catalog))

    groupings = {
        "groups": [
            {
                "name": "Initial setup and scaffolding",
                "slug": "setup",
                "rationale": "r",
                "capability": "platform/foundation",
                "ruleIds": ["RULE-001"],
                "bootstrap": True,
            },
            {
                "name": "Alpha",
                "slug": "alpha",
                "rationale": "r",
                "capability": "cap",
                "ruleIds": ["RULE-002"],
            },
        ],
        "verification": {"ok": True},
    }
    write_text_atomic(analysis / "GROUPINGS.json", json.dumps(groupings))

    state = {
        "runId": f"run-{name}",
        "created": "2026-11-03T10:00:00+00:00",
        "system": "estate",
        "source": "/tmp/estate",
        "outputDir": str(run),
        "propose": {
            "status": "done",
            "changes": [
                {
                    "changeId": "derive-setup",
                    "slug": "setup",
                    "capability": "platform/foundation",
                    "bootstrap": True,
                    "status": "gate-passed",
                    "ruleIds": ["RULE-001"],
                },
                {
                    "changeId": "derive-alpha",
                    "slug": "alpha",
                    "capability": "cap",
                    "bootstrap": False,
                    "status": "gate-passed",
                    "ruleIds": ["RULE-002"],
                },
            ],
        },
    }
    write_text_atomic(state_dir / "state.json", json.dumps(state))
    return run


def setup(tmp_path: Path):
    run = make_run_dir(tmp_path, "slice-a")
    ctx, findings = load_run(run)
    assert ctx is not None and not findings, [f.render() for f in findings]
    return run, ctx


def test_a_seed_matches_a_consumer_echoed_as_the_prompt_showed_it(tmp_path: Path) -> None:
    # the data-objects prompt shows rule names through one_line (backticks become quotes),
    # so a model echoing the name as shown must still match the rule it consumes
    run = make_run_dir(tmp_path, "slice-a")
    path = run / "analysis" / "rules_result.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))
    catalog["confirmed"][0]["name"] = "Rule `one` | primary"
    catalog["dataObjects"][0]["consumedBy"] = ["Rule 'one' / primary"]
    path.write_text(json.dumps(catalog), encoding="utf-8")
    ctx, findings = load_run(run)
    assert ctx is not None and not findings
    prepare(ctx)
    seed = (run / "openspec" / "changes" / "derive-setup" / "parity" / "seed.sql").read_text(encoding="utf-8")
    assert "Employee" in seed


# ---------------------------------------------------------------------------
# prepare: skeletons


def test_prepare_generates_scenarios_seed_acceptance(tmp_path: Path) -> None:
    run, ctx = setup(tmp_path)
    result = prepare(ctx)
    assert not any(f.level == "error" for f in result.findings)
    change_dir = run / "openspec" / "changes" / "derive-setup"
    scenarios = json.loads((change_dir / "parity" / "scenarios.json").read_text(encoding="utf-8"))
    assert scenarios["scenarios"] == [
        {
            "key": "RULE-001",
            "given": "g",
            "act": "w",
            "expected": "t",
            "edgeCases": [],
            "citation": "modA/core.py:1-2",
            "hash": scenario_hash("g", "w", "t", "", "modA/core.py:1-2"),
        }
    ]
    seed = (change_dir / "parity" / "seed.sql").read_text(encoding="utf-8")
    assert "Employee" in seed and "reserved id range" in seed and "modA/Employee.py:1-9" in seed
    acceptance = (change_dir / "tests" / "acceptance.md").read_text(encoding="utf-8")
    assert "## RULE-001" in acceptance and "closes on parity" in acceptance


def test_prepare_is_write_once_for_harness_and_adapters(tmp_path: Path) -> None:
    run, ctx = setup(tmp_path)
    prepare(ctx)
    harness = run / ".derive-spec" / "parity" / "harness.py"
    adapter = run / ".derive-spec" / "parity" / "adapters" / "act.py"
    harness.write_text("# edited by the project\n", encoding="utf-8")
    adapter.write_text("def perform(s): ...\n", encoding="utf-8")
    second = prepare(ctx)
    assert str(harness) in second.kept and str(adapter) in second.kept
    assert harness.read_text(encoding="utf-8") == "# edited by the project\n"


def test_prepare_appends_config_keys_once(tmp_path: Path) -> None:
    run, ctx = setup(tmp_path)
    (run / "openspec").mkdir(parents=True, exist_ok=True)
    (run / "openspec" / "config.yaml").write_text(
        "schema: spec-driven\ncontext: hand-edited\n", encoding="utf-8"
    )
    prepare(ctx)
    config = (run / "openspec" / "config.yaml").read_text(encoding="utf-8")
    assert "hand-edited" in config and "parity:" in config and "harness:" in config
    prepare(ctx)
    assert config.count("parity:") == 1  # never duplicated


# ---------------------------------------------------------------------------
# prepare: order and index


def test_index_puts_bootstrap_first_by_construction(tmp_path: Path) -> None:
    run, ctx = setup(tmp_path)
    prepare(ctx)
    index = (run / "openspec" / "INDEX.md").read_text(encoding="utf-8")
    assert "Tier 1" in index and "Tier 2" in index
    assert index.index("derive-setup") < index.index("derive-alpha")
    assert " — bootstrap" in index


def test_authored_edges_chain_and_cycles(tmp_path: Path) -> None:
    run, ctx = setup(tmp_path)
    depends = run / "analysis" / "depends.json"
    depends.write_text('{"setup": ["alpha"]}', encoding="utf-8")
    result = prepare(ctx)
    assert any(f.code == "E_PLAN_CYCLE" for f in result.findings)
    # cycle: bootstrap depends on alpha (which depends on bootstrap by default)
    assert "dependency cycle" in " ".join(f.message for f in result.findings)
    # a valid authored edge works: alpha already depends on bootstrap; add nothing
    depends.write_text('{"alpha": ["setup"]}', encoding="utf-8")
    ok = prepare(ctx)
    assert not any(f.code == "E_PLAN_CYCLE" for f in ok.findings)
    assert (run / "openspec" / "INDEX.md").is_file()
    # unknown slug warns but does not abort
    depends.write_text('{"alpha": ["ghost"]}', encoding="utf-8")
    warn = prepare(ctx)
    assert any("unknown slug 'ghost'" in f.message for f in warn.findings)
    assert (run / "openspec" / "INDEX.md").is_file()


def test_rebuild_differs_only_in_stamp(tmp_path: Path) -> None:
    run, ctx = setup(tmp_path)
    prepare(ctx)
    index_path = run / "openspec" / "INDEX.md"

    def strip_time(text: str) -> str:
        return "\n".join(line for line in text.splitlines() if not line.startswith("     at:"))

    before = strip_time(index_path.read_text(encoding="utf-8"))
    prepare(ctx)
    after = strip_time(index_path.read_text(encoding="utf-8"))
    assert before == after


# ---------------------------------------------------------------------------
# record


def _verdicts(run: Path, change: str, **overrides: object) -> str:
    entry = {
        "ruleId": "RULE-001",
        "change": change,
        "verdict": "same",
        "expectedNote": "",
        "runId": "p-1",
        "date": "2026-11-04",
    }
    entry.update(overrides)
    return json.dumps({"verdicts": [entry]})


def test_record_validates_and_stores(tmp_path: Path) -> None:
    run, ctx = setup(tmp_path)
    prepare(ctx)
    recorded, findings = record_verdicts(ctx, _verdicts(run, "derive-setup"))
    assert recorded == 1 and not findings
    store = json.loads(parity_path(run).read_text(encoding="utf-8"))
    assert store["records"][0]["verdict"] == "same"

    # unknown change / unknown rule / bad vocabulary
    _, findings = record_verdicts(ctx, _verdicts(run, "derive-nope"))
    assert any(f.code == "E_PARITY_UNKNOWN" for f in findings)
    _, findings = record_verdicts(ctx, _verdicts(run, "derive-setup", ruleId="RULE-099"))
    assert any(f.code == "E_PARITY_UNKNOWN" for f in findings)
    _, findings = record_verdicts(ctx, _verdicts(run, "derive-setup", verdict="meh"))
    assert any(f.code == "E_PARITY_VOCAB" for f in findings)


SAME_ADAPTERS = {
    "act.py": "def perform(client, side, scenario):\n    return []\n",
    "align.py": "def align(side, seed_sql):\n    return None\n",
    "read_db.py": 'def read(side, seed_sql):\n    return {"Employee": [{"id": 1}]}\n',
}


def run_harness(harness: Path, change_dir: Path, monkeypatch, capsys) -> str:  # noqa: ANN001
    """The generated harness over one change, its adapter seams filled in so every
    scenario is `same`; returns what it printed on stdout."""
    for name, text in SAME_ADAPTERS.items():
        (harness.parent / "adapters" / name).write_text(text, encoding="utf-8")
    monkeypatch.setattr(sys, "path", list(sys.path))
    spec = importlib.util.spec_from_file_location("parity_harness", harness)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.main([str(change_dir)]) == 0
    return capsys.readouterr().out


def test_the_generated_harness_output_records_as_is(tmp_path: Path, monkeypatch, capsys) -> None:
    """The harness ds2 writes, with its adapters filled in, emits verdicts parity record accepts."""
    run, ctx = setup(tmp_path)
    prepare(ctx)
    harness = run / ".derive-spec" / "parity" / "harness.py"
    change_dir = run / "openspec" / "changes" / "derive-setup"
    output = run_harness(harness, change_dir, monkeypatch, capsys)

    scenario = json.loads((change_dir / "parity" / "scenarios.json").read_text(encoding="utf-8"))[
        "scenarios"
    ][0]
    verdicts = json.loads(output)["verdicts"]
    assert [(v["change"], v["scenarioHash"]) for v in verdicts] == [("derive-setup", scenario["hash"])]
    recorded, findings = record_verdicts(ctx, output)
    assert recorded == 1 and not findings, [f.render() for f in findings]
    store = json.loads(parity_path(run).read_text(encoding="utf-8"))
    assert store["records"][0]["scenarioHash"] == scenario["hash"]


def test_a_verdict_without_a_hash_is_stamped_with_the_current_one(tmp_path: Path) -> None:
    run, ctx = setup(tmp_path)
    prepare(ctx)
    recorded, findings = record_verdicts(ctx, _verdicts(run, "derive-setup"))
    assert recorded == 1 and not findings
    store = json.loads(parity_path(run).read_text(encoding="utf-8"))
    assert store["records"][0]["scenarioHash"] == scenario_hash("g", "w", "t", "", "modA/core.py:1-2")


def test_a_store_written_before_hashes_still_loads(tmp_path: Path) -> None:
    run, ctx = setup(tmp_path)
    prepare(ctx)
    old = {
        "records": [{"ruleId": "RULE-001", "change": "derive-setup", "verdict": "same", "date": "2026-11-04"}]
    }
    write_text_atomic(parity_path(run), json.dumps(old))
    status, findings = parity_status(ctx)
    assert status is not None
    setup_change = next(c for c in status["changes"] if c["change"] == "derive-setup")
    assert setup_change["covered"] == 1 and setup_change["stale"] == []  # never handed off: hashless counts


def test_expected_diff_needs_a_change_disposition(tmp_path: Path) -> None:
    run, ctx = setup(tmp_path)
    prepare(ctx)
    unbacked, findings = record_verdicts(ctx, _verdicts(run, "derive-setup", verdict="expected_diff"))
    assert unbacked == 0
    assert any(f.code == "E_PARITY_UNBACKED" for f in findings)
    assert all(
        code in CODES
        for code in ["E_PARITY_UNBACKED", "E_PARITY_VOCAB", "E_PARITY_UNKNOWN", "W_PARITY_MISSING"]
    )

    write_text_atomic(
        store_path(run),
        json.dumps(
            {
                "entries": [
                    {
                        "ruleId": "RULE-001",
                        "disposition": "change",
                        "note": "round half-up instead",
                        "at": "x",
                        "packet": "y",
                    }
                ]
            }
        ),
    )
    backed, findings = record_verdicts(ctx, _verdicts(run, "derive-setup", verdict="expected_diff"))
    assert backed == 1 and not findings
    store = json.loads(parity_path(run).read_text(encoding="utf-8"))
    assert store["records"][-1]["expectedNote"] == "round half-up instead"


# ---------------------------------------------------------------------------
# status


def test_status_missing_and_next(tmp_path: Path) -> None:
    run, ctx = setup(tmp_path)
    prepare(ctx)
    status, findings = parity_status(ctx)
    assert status is not None
    assert status["missing"] == 2  # one rule per change, none recorded
    assert any(f.code == "W_PARITY_MISSING" for f in findings)
    assert status["next"] == "derive-setup"  # bootstrap first, deps trivially met

    record_verdicts(ctx, _verdicts(run, "derive-setup"))
    status, _ = parity_status(ctx)
    assert status is not None and status["missing"] == 1


# ---------------------------------------------------------------------------
# CLI end to end


def test_cli_prepare_record_status(tmp_path: Path) -> None:
    run, _ctx = setup(tmp_path)
    runner = CliRunner()
    prepared = runner.invoke(app, ["parity", "prepare", str(run), "--json"])
    assert prepared.exit_code == 0, prepared.output
    assert (run / "openspec" / "INDEX.md").is_file()

    status = runner.invoke(app, ["parity", "status", str(run), "--json"])
    assert status.exit_code == 1  # everything missing
    payload = json.loads(status.output)
    assert payload["missing"] == 2 and payload["next"] == "derive-setup"

    recorded = runner.invoke(
        app, ["parity", "record", str(run), "--json"], input=_verdicts(run, "derive-setup")
    )
    assert recorded.exit_code == 0
    assert json.loads(recorded.output)["recorded"] == 1

    bad = runner.invoke(app, ["parity", "record", str(run), "--json"], input="not json")
    assert bad.exit_code == 2

    final = runner.invoke(app, ["parity", "status", str(run), "--json"])
    assert final.exit_code == 1  # the capability change still lacks its verdict
    assert json.loads(final.output)["changes"][1]["covered"] == 0


def test_cli_needs_a_completed_run(tmp_path: Path) -> None:
    empty = tmp_path / "nothing"
    empty.mkdir()
    result = CliRunner().invoke(app, ["parity", "prepare", str(empty), "--json"])
    assert result.exit_code == 2


def test_record_accepts_the_documented_stdin_flag(tmp_path: Path) -> None:
    # the spec and the generated guidance say `ds2 parity record --stdin <run>`
    with_flag = make_run_dir(tmp_path, "flag")
    without = make_run_dir(tmp_path, "plain")
    runner = CliRunner()
    for run, args in ((with_flag, ["--stdin"]), (without, [])):
        assert load_run(run)[0] is not None
        prepare(load_run(run)[0])  # type: ignore[arg-type]
        result = runner.invoke(
            app, ["parity", "record", *args, str(run), "--json"], input=_verdicts(run, "derive-setup")
        )
        assert result.exit_code == 0, result.output
        assert json.loads(result.output)["recorded"] == 1
    assert parity_path(with_flag).read_bytes() == parity_path(without).read_bytes()
