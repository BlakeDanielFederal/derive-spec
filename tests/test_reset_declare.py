"""Declaring the database each side may reset (add-database-reset-and-act-checks group 4, D4, D11)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from conftest import FakeOpenSpec
from test_acts_draft import TEMPLATE, good_reply, invoke, make_acts_run, with_reset
from test_parity_prepare import cli, codes, run_with_config

from derive_spec_v2.parity import config_path, recorded_databases, resolve_databases


def parity_block(workspace: Path) -> dict:
    return yaml.safe_load(config_path(workspace).read_text())["parity"]


@pytest.mark.parametrize(
    ("text", "found", "error"),
    [
        ("schema: spec-driven\n", {}, False),
        ("parity:\n  legacyDatabase: conduit_legacy\n", {"legacy": "conduit_legacy"}, False),
        (
            "parity:\n  legacyDatabase: a\n  modernDatabase: conduit-port\n",
            {"legacy": "a", "modernized": "conduit-port"},
            False,
        ),
        ("parity:\n  legacyDatabase: 'x; drop'\n", {}, True),
        ("parity:\n  legacyDatabase: 5\n", {}, True),
    ],
)
def test_recorded_databases(tmp_path: Path, text: str, found: dict, error: bool) -> None:
    run = run_with_config(tmp_path, text)
    databases, findings = recorded_databases(run)
    assert databases == found and ([f.code for f in findings] == ["E_CONFIG"]) == error


def test_a_flag_fills_an_undeclared_side_and_a_contradiction_is_refused(tmp_path: Path) -> None:
    run = run_with_config(tmp_path, "parity:\n  legacyDatabase: conduit_legacy\n")
    merged, findings = resolve_databases(run, {"legacy": "conduit_legacy", "modernized": "conduit_port"})
    assert merged == {"legacy": "conduit_legacy", "modernized": "conduit_port"} and findings == []
    refused, findings = resolve_databases(run, {"legacy": "conduit_prod"})
    assert refused is None and [f.code for f in findings] == ["E_CONFIG"]
    assert "conduit_prod contradicts parity.legacyDatabase: conduit_legacy" in findings[0].message


def test_prepare_records_the_declaration_and_keeps_every_other_line(tmp_path: Path) -> None:
    run = run_with_config(tmp_path, "schema: spec-driven\n# keep this comment\nparity:\n  interface: http\n")
    code, payload = cli(run, "--legacy-database", "conduit_legacy")
    assert code in (0, 1), payload
    text = config_path(run).read_text()
    assert "# keep this comment" in text
    assert parity_block(run)["legacyDatabase"] == "conduit_legacy"
    assert parity_block(run)["legacyDb"] == "DS2_PARITY_LEGACY_DB"  # the variable's NAME
    assert "://" not in text and "modernDatabase" not in text


def test_a_contradicting_flag_on_prepare_writes_nothing(tmp_path: Path) -> None:
    run = run_with_config(tmp_path, "schema: spec-driven\nparity:\n  legacyDatabase: conduit_legacy\n")
    before = config_path(run).read_bytes()
    code, payload = cli(run, "--legacy-database", "conduit_prod")
    assert code == 2 and codes(payload) == ["E_CONFIG"]
    assert config_path(run).read_bytes() == before and not (run / "openspec" / "INDEX.md").exists()


def test_acts_draft_records_the_declaration_before_propose(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = make_acts_run(tmp_path, 1, declared=False)
    assert not config_path(run).exists()  # not proposed yet: no workspace config
    result = invoke(
        monkeypatch, with_reset({TEMPLATE: good_reply}), str(run), "--legacy-database", "conduit_legacy"
    )
    assert result.exit_code in (0, 1), result.output
    assert config_path(run).read_text() == (
        "parity:\n  legacyDatabase: conduit_legacy\n  legacyDb: DS2_PARITY_LEGACY_DB\n"
    )
    assert not (run / "openspec" / "changes").exists()  # the scaffold is still propose's


def test_acts_draft_refuses_a_contradiction_before_any_call(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = make_acts_run(tmp_path, 1, declared=False)
    config_path(run).parent.mkdir(parents=True)
    config_path(run).write_text("parity:\n  legacyDatabase: conduit_legacy\n")
    stub = with_reset({TEMPLATE: good_reply})
    result = invoke(monkeypatch, stub, str(run), "--legacy-database", "conduit_prod")
    assert result.exit_code == 2 and [f["code"] for f in json.loads(result.output)["findings"]] == [
        "E_CONFIG"
    ]
    assert stub.calls == [] and not (run / ".derive-spec" / "journal.jsonl").exists()


def test_an_invalid_name_is_refused(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = make_acts_run(tmp_path, 1, declared=False)
    result = invoke(monkeypatch, with_reset({TEMPLATE: good_reply}), str(run), "--legacy-database", "a b")
    assert result.exit_code == 2 and "E_CONFIG" in result.output and not config_path(run).exists()


def test_propose_initializes_a_workspace_that_only_has_a_parity_config(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from derive_spec_v2.propose import openspec_cli

    calls: list[list[str]] = []
    monkeypatch.setattr(openspec_cli, "_run", lambda args, cwd, timeout: calls.append(args) or "")
    out = tmp_path / "run"
    (out / "openspec").mkdir(parents=True)
    (out / "openspec" / "config.yaml").write_text("parity:\n  legacyDatabase: conduit_legacy\n")
    openspec_cli.init_workspace(out, "ctx")
    assert calls and calls[0][0] == "init"
    data = yaml.safe_load((out / "openspec" / "config.yaml").read_text())
    assert data["parity"] == {"legacyDatabase": "conduit_legacy"} and data["context"] == "ctx"
    calls.clear()
    (out / "openspec" / "changes").mkdir()
    openspec_cli.init_workspace(out, "ctx")
    assert calls == []  # already initialized


def test_a_target_records_its_own_declaration(tmp_path: Path, fake: FakeOpenSpec) -> None:
    from test_acts_prepare import legacy_files
    from test_handoff import make_run, make_target

    from derive_spec_v2.handoff import run_handoff

    run = make_run(tmp_path, failed=False)
    legacy_files(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    code, payload = cli(target, "--legacy-database", "conduit_legacy", "--modern-database", "conduit_port")
    assert code in (0, 1), payload
    block = parity_block(target)
    assert (block["legacyDatabase"], block["modernDatabase"], block["modernDb"]) == (
        "conduit_legacy",
        "conduit_port",
        "DS2_PARITY_MODERN_DB",
    )
    assert not config_path(run).exists() or "legacyDatabase" not in config_path(run).read_text()


# -- verification fixes ----------------------------------------------------------------------


@pytest.mark.parametrize("name", ["null", "on", "true", "yes"])
def test_a_yaml_keyword_name_round_trips(tmp_path: Path, monkeypatch, name: str) -> None:  # type: ignore[no-untyped-def]
    run = make_acts_run(tmp_path, 1, declared=False)
    result = invoke(monkeypatch, with_reset({TEMPLATE: good_reply}), str(run), "--legacy-database", name)
    assert result.exit_code in (0, 1), result.output
    assert recorded_databases(run) == ({"legacy": name}, [])


def test_a_name_with_a_trailing_newline_is_refused(tmp_path: Path) -> None:
    run = run_with_config(tmp_path, "schema: spec-driven\n")
    refused, findings = resolve_databases(run, {"legacy": "conduit_legacy\n"})
    assert refused is None and [f.code for f in findings] == ["E_CONFIG"]


def test_acts_draft_records_into_an_existing_config_and_keeps_its_lines(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = make_acts_run(tmp_path, 1, declared=False)
    config_path(run).parent.mkdir(parents=True)
    config_path(run).write_text("schema: spec-driven\n# keep me\nparity:\n  interface: http\n")
    invoke(monkeypatch, with_reset({TEMPLATE: good_reply}), str(run), "--legacy-database", "conduit_legacy")
    text = config_path(run).read_text()
    assert "# keep me" in text and parity_block(run)["legacyDatabase"] == "conduit_legacy"
    assert parity_block(run)["interface"] == "http"
