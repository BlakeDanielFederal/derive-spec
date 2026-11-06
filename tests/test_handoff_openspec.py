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
    assert [a["id"] for a in status["artifacts"]] == ["proposal", "specs", "design", "parity", "tasks"]
    assert sorted(status["applyRequires"]) == ["parity", "tasks"]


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
    assert states["parity"] == "ready"
    assert status["isComplete"] is False
    apply = openspec(project, "instructions", "apply", "--change", "add-missed-rule")
    assert apply["state"] == "blocked" and "parity" in apply["missingArtifacts"]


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
    handed = cli.invoke(app, ["handoff", str(run), "--into", str(target), "--tools", "claude", "--json"])
    assert handed.exit_code == 0, handed.output
    payload = json.loads(handed.output)
    exported = payload["exported"]
    assert len(exported) == 2 and payload["unexported"] == []
    assert not [f for f in payload["findings"] if f["level"] == "error"]
    assert (target / ".claude" / "skills" / "openspec-apply-change" / "SKILL.md").is_file()

    change = exported[0]
    status = openspec(target, "status", "--change", change)
    assert status["schemaName"] == SCHEMA_NAME
    assert len(status["artifacts"]) == 5 and all(a["status"] == "done" for a in status["artifacts"])
    assert sorted(status["applyRequires"]) == ["parity", "tasks"]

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

    again = cli.invoke(app, ["handoff", str(run), "--into", str(target), "--json"])
    assert again.exit_code == 0, again.output
    repeat = json.loads(again.output)
    assert repeat["exported"] == [] and sorted(repeat["kept"]) == sorted(exported)
