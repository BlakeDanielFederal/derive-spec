"""The handoff against the real openspec CLI (marker: openspec)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from derive_spec_v2.handoff import SCHEMA_NAME, schema_bundle
from derive_spec_v2.propose import openspec_cli as osc

pytestmark = pytest.mark.openspec


def openspec(cwd: Path, *args: str) -> dict:
    proc = subprocess.run(["openspec", *args, "--json"], cwd=cwd, capture_output=True, text=True, check=False)
    assert proc.stdout.strip(), proc.stderr
    return json.loads(proc.stdout)


def install_bundle(project: Path) -> None:
    for rel, data in schema_bundle().items():
        path = project / "openspec" / "schemas" / SCHEMA_NAME / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "target"
    root.mkdir()
    osc.init_target(root, "none")
    install_bundle(root)
    return root


def test_the_bundle_validates_and_drives_a_change(project: Path) -> None:
    ok, issues = osc.schema_validate_result(osc.schema_validate(project, SCHEMA_NAME))
    assert ok, issues

    osc.new_change(project, "port-something")
    meta = project / "openspec" / "changes" / "port-something" / ".openspec.yaml"
    text = meta.read_text(encoding="utf-8")
    meta.write_text(
        "\n".join(f"schema: {SCHEMA_NAME}" if ln.startswith("schema:") else ln for ln in text.splitlines())
        + "\n",
        encoding="utf-8",
    )
    status = openspec(project, "status", "--change", "port-something")
    assert status["schemaName"] == SCHEMA_NAME
    assert [a["id"] for a in status["artifacts"]] == [
        "proposal",
        "specs",
        "design",
        "parity",
        "test-plan",
        "tasks",
        "verify",
    ]  # add-test-first-port-closure (D2, D3)
    assert sorted(status["applyRequires"]) == ["parity", "tasks", "test-plan"]


def test_a_new_port_change_waits_for_its_evidence(project: Path) -> None:
    proc = subprocess.run(
        ["openspec", "new", "change", "add-missed-rule", "--schema", SCHEMA_NAME],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    change = project / "openspec" / "changes" / "add-missed-rule"
    (change / "proposal.md").write_text("# Proposal\n\n## Why\nA missed rule.\n", encoding="utf-8")
    (change / "specs" / "cap").mkdir(parents=True)
    (change / "specs" / "cap" / "spec.md").write_text("# Spec Delta\n", encoding="utf-8")
    status = openspec(project, "status", "--change", "add-missed-rule")
    states = {a["id"]: a["status"] for a in status["artifacts"]}
    assert states["parity"] == "ready" and states["test-plan"] == "blocked"
    assert status["isComplete"] is False
    apply = openspec(project, "instructions", "apply", "--change", "add-missed-rule")
    assert apply["state"] == "blocked" and "parity" in apply["missingArtifacts"]
    # the ledger alone keeps apply blocked once the evidence exists (D2)
    (change / "tests").mkdir()
    (change / "tests" / "acceptance.md").write_text("# Acceptance\n", encoding="utf-8")
    (change / "design.md").write_text("# Design\n", encoding="utf-8")
    (change / "tasks.md").write_text("# Tasks\n\n- [ ] 1.1 do it\n", encoding="utf-8")
    apply = openspec(project, "instructions", "apply", "--change", "add-missed-rule")
    assert apply["state"] == "blocked" and apply["missingArtifacts"] == ["test-plan"]
    status = openspec(project, "status", "--change", "add-missed-rule")
    assert {a["id"]: a["status"] for a in status["artifacts"]}["verify"] == "blocked"


# ---------------------------------------------------------------------------
# end to end: stub pipeline → parity prepare → handoff → the real CLI in the target


def test_handoff_end_to_end(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from test_e2e_stub import FIXTURE, make_full_stub
    from typer.testing import CliRunner

    from derive_spec_v2.cli import app

    stub = make_full_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: stub)
    cli = CliRunner()
    run = tmp_path / "derived"
    ran = cli.invoke(app, ["run", str(FIXTURE), "--output", str(run), "--target-stack", "Go 1.23"])
    assert ran.exit_code == 0, ran.output
    assert cli.invoke(app, ["parity", "prepare", str(run), "--json"]).exit_code == 0

    target = tmp_path / "target"
    target.mkdir()
    handed = cli.invoke(
        app, ["handoff", "export", str(run), "--into", str(target), "--tools", "claude", "--json"]
    )
    assert handed.exit_code == 0, handed.output
    payload = json.loads(handed.output)
    exported = payload["exported"]
    assert len(exported) == 2 and payload["unexported"] == []
    assert not [f for f in payload["findings"] if f["level"] == "error"]
    assert (target / ".claude" / "skills" / "openspec-apply-change" / "SKILL.md").is_file()

    change = exported[0]
    status = openspec(target, "status", "--change", change)
    assert status["schemaName"] == SCHEMA_NAME
    states = {a["id"]: a["status"] for a in status["artifacts"]}
    assert len(states) == 7  # add-test-first-port-closure: test-plan is exported done, verify waits for apply
    assert (
        all(state == "done" for aid, state in states.items() if aid != "verify")
        and states["verify"] == "ready"
    )
    assert sorted(status["applyRequires"]) == ["parity", "tasks", "test-plan"]

    apply = openspec(target, "instructions", "apply", "--change", change)
    text = apply["instruction"] + "\n".join(apply.get("operationGuidance") or [])
    assert "python .derive-spec/parity/harness.py openspec/changes/<change-id>" in text
    assert "ds2 parity record --stdin ." in text and "openspec/INDEX.md" in text
    assert "Ticked tasks do not close the change" in apply["instruction"]
    archive = openspec(target, "instructions", "archive", "--change", change)
    assert "ds2 parity status ." in "\n".join(archive.get("operationGuidance") or [])

    parity = openspec(target, "instructions", "parity", "--change", change)
    assert "## <KEY> — " in parity["template"]
    assert "changes only to correct what the legacy system does" in parity["instruction"]
    specs = openspec(target, "instructions", "specs", "--change", change)
    assert "(RULE-NNN)" in specs["instruction"] and "`change`" in specs["instruction"]
    proposal = openspec(target, "instructions", "proposal", "--change", change)
    assert "spec-driven" in proposal["instruction"]

    # target-only work stays on spec-driven, free of port rules
    osc.new_change(target, "add-ci-pipeline")
    ci = openspec(target, "instructions", "proposal", "--change", "add-ci-pipeline")
    assert openspec(target, "status", "--change", "add-ci-pipeline")["schemaName"] == "spec-driven"
    rules = "\n".join(ci.get("rules") or [])
    assert "RULE-NNN" not in rules and "acceptance" not in rules and "evidence" not in rules
    assert "legacy-port" not in ci["instruction"]

    again = cli.invoke(app, ["handoff", "export", str(run), "--into", str(target), "--json"])
    assert again.exit_code == 0, again.output
    repeat = json.loads(again.output)
    assert repeat["exported"] == [] and sorted(repeat["kept"]) == sorted(exported)


# ---------------------------------------------------------------------------
# reconciliation end to end (add-handoff-reconciliation)

_SPEC_HEAD = (
    "# Spec Delta\n\n## Purpose\nThe listed capability carries the derived behavior of the rebuilt "
    "system, traced to cited legacy code.\n\n## ADDED Requirements\n\n"
)


def _requirement(name: str, then: str) -> str:
    return (
        f"### Requirement: {name}\nThe system SHALL {then}.\n\n"
        f"#### Scenario: {name.split(' (')[0]}\n- **WHEN** payroll runs\n- **THEN** it {then}\n\n"
    )


def _rewrite(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, (path, old)
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_reconciliation_end_to_end(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from test_e2e_stub import FIXTURE, make_full_stub
    from typer.testing import CliRunner

    from derive_spec_v2.cli import app

    stub = make_full_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: stub)
    cli = CliRunner()
    run = tmp_path / "derived"
    assert (
        cli.invoke(app, ["run", str(FIXTURE), "--output", str(run), "--target-stack", "Go 1.23"]).exit_code
        == 0
    )
    # the stub drafts one generic requirement per change; give each rule its keyed
    # requirement, as ds2's real drafts do, before the run is prepared and frozen
    changes = run / "openspec" / "changes"
    (changes / "derive-tiny-cobol-setup" / "specs" / "platform" / "foundation" / "spec.md").write_text(
        _SPEC_HEAD
        + _requirement("Overtime multiplier (RULE-001)", "pays overtime at 1.5x")
        + _requirement("Check records (RULE-004)", "creates a check record per employee"),
        encoding="utf-8",
    )
    (changes / "derive-payroll-guards" / "specs" / "payroll" / "guards" / "spec.md").write_text(
        _SPEC_HEAD
        + _requirement("Deduction cap (RULE-002)", "caps deductions at 500")
        + _requirement("Hours range (RULE-003)", "accepts hours from 1 to 80"),
        encoding="utf-8",
    )
    assert cli.invoke(app, ["parity", "prepare", str(run), "--json"]).exit_code == 0
    target = tmp_path / "target"
    target.mkdir()
    handed = cli.invoke(
        app, ["handoff", "export", str(run), "--into", str(target), "--tools", "none", "--json"]
    )
    assert handed.exit_code == 0, handed.output

    fresh = cli.invoke(app, ["handoff", "check", str(target), "--json"])
    assert fresh.exit_code == 0, fresh.output
    assert json.loads(fresh.output)["counts"]["untouched"] == 4

    # add-test-first-port-closure (D1-D3): the real CLI sees schema version 2 in the target
    valid = openspec(target, "schema", "validate", "legacy-port")
    assert valid["valid"] is True, valid
    exported_status = openspec(target, "status", "--change", "derive-tiny-cobol-setup")
    assert exported_status["schemaName"] == "legacy-port"
    artifact_states = {a["id"]: a["status"] for a in exported_status["artifacts"]}
    assert artifact_states["test-plan"] == "done" and artifact_states["verify"] == "ready"
    assert sorted(exported_status["applyRequires"]) == ["parity", "tasks", "test-plan"]
    apply = openspec(target, "instructions", "apply", "--change", "derive-tiny-cobol-setup")
    assert apply["state"] == "ready"
    assert any("tests/test-plan.md" in g for g in apply.get("operationGuidance", []))
    ledger_instr = openspec(target, "instructions", "test-plan", "--change", "derive-tiny-cobol-setup")
    assert (
        "Proof" in ledger_instr["instruction"]
        and "| Key | Requirement | Scenario |" in ledger_instr["template"]
    )

    # a verdict recorded before the operator touches anything
    pre = {"verdicts": [{"ruleId": "RULE-001", "change": "derive-tiny-cobol-setup", "verdict": "same"}]}
    assert cli.invoke(app, ["parity", "record", "--stdin", str(target)], input=json.dumps(pre)).exit_code == 0

    setup = target / "openspec" / "changes" / "derive-tiny-cobol-setup"
    guards = target / "openspec" / "changes" / "derive-payroll-guards"
    setup_spec = setup / "specs" / "platform" / "foundation" / "spec.md"
    guards_spec = guards / "specs" / "payroll" / "guards" / "spec.md"
    # correct RULE-001 (both files), deviate RULE-004 (spec only)
    _rewrite(
        setup / "tests" / "acceptance.md", "Then: Overtime multiplier is 1.5x applies", "Then: overtime is 2x"
    )
    _rewrite(setup_spec, "it pays overtime at 1.5x", "it pays overtime at 2x")
    _rewrite(setup_spec, "it creates a check record per employee", "it creates one batched check record")
    # refute RULE-003 (both removed), add a missed rule in place
    text = guards_spec.read_text(encoding="utf-8")
    guards_spec.write_text(text.split("### Requirement: Hours range")[0], encoding="utf-8")
    acceptance = guards / "tests" / "acceptance.md"
    text = acceptance.read_text(encoding="utf-8")
    head, _, _ = text.partition("## RULE-003")
    acceptance.write_text(
        head
        + "## derive-payroll-guards/h1 — Negative pay is rejected\n\nGiven: an employee\nWhen: net pay is "
        "negative\nThen: the record is rejected\n\nEdge cases: none\nCitation: `PAYROLL.cbl:1-3`\n",
        encoding="utf-8",
    )
    with guards_spec.open("a", encoding="utf-8") as handle:
        handle.write("\n" + _requirement("Negative pay (derive-payroll-guards/h1)", "rejects negative pay"))
    archived = subprocess.run(
        ["openspec", "archive", "derive-payroll-guards", "--yes"],
        cwd=target,
        capture_output=True,
        text=True,
        check=False,
    )
    assert archived.returncode == 0, archived.stdout + archived.stderr

    checked = cli.invoke(app, ["handoff", "check", str(target), "--json"])
    assert checked.exit_code == 1
    report = json.loads(checked.output)
    by_key = {
        (c["change"], k["key"]): (c["location"], k["classification"], k["tier"])
        for c in report["changes"]
        for k in c["keys"]
    }
    assert by_key == {
        ("derive-tiny-cobol-setup", "RULE-001"): ("active", "correction", "resolved"),
        ("derive-tiny-cobol-setup", "RULE-004"): ("active", "deviation", "verified"),
        ("derive-payroll-guards", "RULE-002"): ("archived", "untouched", "verified"),
        ("derive-payroll-guards", "RULE-003"): ("archived", "refuted", None),
        ("derive-payroll-guards", "derive-payroll-guards/h1"): ("archived", "added", "resolved"),
    }
    assert [f["code"] for f in report["findings"]] == ["W_HANDOFF_DEVIATION_UNBACKED"]

    backed = cli.invoke(
        app, ["packet", "set", str(target), "RULE-004", "change", "--note", "batched checks, same totals"]
    )
    assert backed.exit_code == 0, backed.output
    clean = cli.invoke(app, ["handoff", "check", str(target), "--json"])
    assert clean.exit_code == 0 and json.loads(clean.output)["findings"] == []

    regenerated = cli.invoke(app, ["parity", "prepare", str(target), "--json"])
    assert regenerated.exit_code == 0, regenerated.output
    scenarios = json.loads((setup / "parity" / "scenarios.json").read_text(encoding="utf-8"))
    assert scenarios["generatedFrom"] == "tests/acceptance.md"
    assert next(s for s in scenarios["scenarios"] if s["key"] == "RULE-001")["expected"] == "overtime is 2x"

    status = cli.invoke(app, ["parity", "status", str(target), "--json"])
    assert status.exit_code == 1
    stale = [f for f in json.loads(status.output)["findings"] if f["code"] == "W_PARITY_STALE"]
    assert [f["element"] for f in stale] == ["RULE-001"]

    home = tmp_path / "tracker"
    assert cli.invoke(app, ["tracker", "init", str(FIXTURE), "--home", str(home)]).exit_code == 0
    built = cli.invoke(app, ["tracker", "build", "--home", str(home), "--json"])
    assert built.exit_code == 0, built.output
    data = json.loads((home / "data" / "tracker.json").read_text(encoding="utf-8"))
    (row,) = [r for r in data["runs"] if r["directory"] == "derived"]
    assert row["reconciliation"] == {
        "untouched": 1,
        "correction": 1,
        "deviation": 1,
        "evidence-only": 0,
        "omitted": 0,
        "refuted": 1,
        "added": 1,
        "archived": 1,
    }
