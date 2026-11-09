"""CLI smoke tests."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from conftest import sample_card
from typer.testing import CliRunner

from derive_spec_v2 import __version__
from derive_spec_v2.cli import app
from derive_spec_v2.models.rules import FoldedRule, RuleCatalog
from derive_spec_v2.models.state import RunStateDoc, StageStatus
from derive_spec_v2.state import StateStore


def test_help_lists_command_surface() -> None:
    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "ds2" in result.output


def test_version() -> None:
    result = CliRunner().invoke(app, ["version"])
    assert result.exit_code == 0
    assert __version__ in result.output


# ---------------------------------------------------------------------------
# run lifecycle (fix-review-findings group 7)

FIXTURE = Path(__file__).parent / "fixtures" / "tiny-cobol"


def _tree(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def _extracted(tmp_path: Path, monkeypatch) -> Path:  # type: ignore[no-untyped-def]
    from test_e2e_stub import make_full_stub

    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: make_full_stub())
    output = tmp_path / "derived"
    result = CliRunner().invoke(app, ["extract", str(FIXTURE), "--output", str(output), "-r", "claude"])
    assert result.exit_code == 0, result.output
    return output


def _codes(result) -> list[str]:  # noqa: ANN001
    return [f["code"] for f in json.loads(result.stdout)["findings"]]


@pytest.mark.parametrize("command", ["group", "propose"])
def test_force_on_a_stage_command_is_refused_and_discards_nothing(  # type: ignore[no-untyped-def]
    tmp_path: Path, monkeypatch, command: str
) -> None:
    output = _extracted(tmp_path, monkeypatch)
    before = _tree(output)
    result = CliRunner().invoke(app, [command, str(output), "--force", "--json"])
    assert result.exit_code == 2, result.output
    finding = json.loads(result.stdout)["findings"][0]
    assert finding["code"] == "E_CONFIG"
    assert f"ds2 run {FIXTURE.resolve()} --output {output.resolve()} --force" in finding["message"]
    assert f"ds2 propose {output.resolve()} --only <slug> --redraft" in finding["message"]
    assert _tree(output) == before


def test_extract_force_moves_the_earlier_run_aside(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from test_e2e_stub import make_full_stub

    output = _extracted(tmp_path, monkeypatch)
    old = StateStore(output).load()
    assert old is not None
    before = _tree(output)
    fresh = make_full_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: fresh)
    result = CliRunner().invoke(app, ["extract", str(FIXTURE), "--output", str(output), "--force", "--json"])
    assert result.exit_code == 0, result.output
    aside = output / ".derive-spec" / "previous" / old.runId
    assert json.loads(result.stdout)["movedAside"] == str(aside)
    moved = {rel: sha for rel, sha in before.items() if not rel.endswith(".lock")}
    assert _tree(aside) == moved  # every earlier file, byte for byte, at its relative path
    assert [c for c in fresh.calls if c.phase == "extract"]  # the new run mined for itself


def test_an_unknown_runner_is_refused_before_any_state(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from test_e2e_stub import make_full_stub

    output = tmp_path / "out"
    result = CliRunner().invoke(app, ["run", str(FIXTURE), "-o", str(output), "-r", "claud", "--json"])
    assert result.exit_code == 2, result.output
    finding = json.loads(result.stdout)["findings"][0]
    assert finding["code"] == "E_CONFIG" and "claud" in finding["message"]
    assert not (output / ".derive-spec" / "state.json").exists()

    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: make_full_stub())
    started = CliRunner().invoke(app, ["extract", str(FIXTURE), "-o", str(output), "-r", "claude"])
    assert started.exit_code == 0, started.output


def test_an_unknown_recorded_runner_is_a_setup_error(tmp_path: Path) -> None:
    import typer

    from derive_spec_v2.cli import _runner_for
    from derive_spec_v2.config import Config

    cfg = Config()
    cfg.runner.type = "claud"  # type: ignore[assignment]  # a hand-edited state.json
    with pytest.raises(typer.Exit) as stopped:
        _runner_for(cfg)
    assert stopped.value.exit_code == 2


@pytest.mark.parametrize("command", ["run", "doctor"])
@pytest.mark.parametrize("config", ["unclosed", "missing"])
def test_a_malformed_or_missing_config_is_e_config(tmp_path: Path, command: str, config: str) -> None:
    path = tmp_path / ("bad.yaml" if config == "unclosed" else "nonexistent.yaml")
    if config == "unclosed":
        path.write_text("runner: [unclosed\n", encoding="utf-8")
    argv = [command, *([str(FIXTURE), "-o", str(tmp_path / "out")] if command == "run" else [])]
    result = CliRunner().invoke(app, [*argv, "--config", str(path), "--json"])
    assert result.exit_code == 2, result.output
    assert result.exception is None or isinstance(result.exception, SystemExit)  # no traceback
    finding = json.loads(result.stdout)["findings"][0]
    assert finding["code"] == "E_CONFIG" and path.name in finding["message"]
    assert not (tmp_path / "out").exists()


def test_status_of_a_missing_run_is_json(tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["status", str(tmp_path / "missing"), "--json"])
    assert result.exit_code == 2, result.output
    assert _codes(result) == ["E_CONFIG"]


@pytest.mark.parametrize(
    "argv",
    [
        ["report", "{missing}"],
        ["resume", "{missing}"],
        ["tracker", "init", "{missing}", "--home", "{home}"],
        ["run", "{src}", "--output", "{run}"],  # _prepare: the run already exists
        ["group", "{missing}"],  # _prepare: no source
    ],
)
def test_setup_errors_are_json_under_json(tmp_path: Path, monkeypatch, argv: list[str]) -> None:  # type: ignore[no-untyped-def]
    run = _extracted(tmp_path, monkeypatch)
    fill = {"missing": tmp_path / "missing", "home": tmp_path / "home", "src": FIXTURE, "run": run}
    result = CliRunner().invoke(app, [*(a.format(**fill) for a in argv), "--json"])
    assert result.exit_code == 2, result.output
    assert result.stderr == ""
    assert _codes(result) and _codes(result)[0] in {"E_CONFIG", "E_SOURCE_MISSING"}


def _folded_run(tmp_path: Path) -> Path:
    """A run extracted before merged duplicates left `confirmed`: 15 of its 20
    confirmed rules are also folded entries."""
    output = tmp_path / "run"
    confirmed = [
        sample_card(f"Rule {n}", source=f"src/m{n}.py:1-5").model_copy(update={"ruleId": f"RULE-{n:03d}"})
        for n in range(1, 21)
    ]
    folded = [FoldedRule(name=f"Rule {n}", source=f"src/m{n}.py:1-5", into="Rule 1") for n in range(6, 21)]
    catalog = RuleCatalog(system="s", mode="lenses", confirmed=confirmed, folded=folded)
    (output / "analysis").mkdir(parents=True)
    (output / "analysis" / "rules_result.json").write_text(
        catalog.model_dump_json(indent=1, by_alias=True), encoding="utf-8"
    )
    state = RunStateDoc(
        runId="run-x",
        created="2026-11-08T00:00:00+00:00",
        system="s",
        source=str(tmp_path),
        outputDir=str(output),
    )
    state.extract.status = StageStatus.DONE
    StateStore(output).save(state)
    (output / ".derive-spec" / "journal.jsonl").write_text('{"type": "stage"}\n', encoding="utf-8")
    return output


def test_status_flags_folded_rules_still_confirmed_and_writes_nothing(tmp_path: Path) -> None:
    output = _folded_run(tmp_path)
    before = _tree(output)
    result = CliRunner().invoke(app, ["status", str(output), "--json"])
    assert result.exit_code == 0, result.output
    flagged = [f for f in json.loads(result.stdout)["findings"] if f["code"] == "W_CATALOG_FOLDED_CONFIRMED"]
    assert len(flagged) == 1 and flagged[0]["level"] == "warning"
    assert "15 rule(s)" in flagged[0]["message"]
    assert all(f"RULE-{n:03d}" in flagged[0]["message"] for n in range(6, 21))
    assert "RULE-005" not in flagged[0]["message"]
    assert _tree(output) == before


def test_force_keeps_the_operators_analysis_inputs_in_place(tmp_path: Path) -> None:
    # topology.json (read when sharding) and depends.json (authored edges) are the operator's
    # inputs, like the parity adapters: a forced restart keeps them where the new run reads them
    from derive_spec_v2.cli import _move_aside

    output = tmp_path / "out"
    analysis = output / "analysis"
    analysis.mkdir(parents=True)
    (analysis / "topology.json").write_text('{"root": {}}', encoding="utf-8")
    (analysis / "depends.json").write_text('{"alpha": ["setup"]}', encoding="utf-8")
    (analysis / "rules_result.json").write_text("{}", encoding="utf-8")
    (output / ".derive-spec").mkdir()
    (output / ".derive-spec" / "state.json").write_text("{}", encoding="utf-8")

    aside = _move_aside(output, "run-1")
    assert aside is not None
    assert (analysis / "topology.json").read_text(encoding="utf-8") == '{"root": {}}'
    assert (analysis / "depends.json").read_text(encoding="utf-8") == '{"alpha": ["setup"]}'
    assert not (analysis / "rules_result.json").exists()
    assert (aside / "analysis" / "rules_result.json").is_file()
    assert (aside / ".derive-spec" / "state.json").is_file()
    assert not (aside / "analysis" / "topology.json").exists()
