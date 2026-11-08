"""The full pipeline through the CLI: stub drafting, real openspec CLI.

`ds2 run` on the tiny-cobol fixture: lens-mode extraction → referee → P0 panel
→ bootstrap-first grouping → two gate-passed changes → report. Proves the
stages compose, the bootstrap change comes first, the partition holds, and the
source tree is never touched.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from conftest import StubRunner
from test_propose_pipeline import CAP_RE, valid_design, valid_proposal, valid_spec, valid_tasks
from typer.testing import CliRunner

from derive_spec_v2.cli import app

pytestmark = pytest.mark.openspec

FIXTURE = Path(__file__).parent / "fixtures" / "tiny-cobol"


def _card(name: str, source: str, category: str, priority: str = "P1") -> dict:
    return {
        "name": name,
        "category": category,
        "priority": priority,
        "source": source,
        "plainEnglish": f"{name}.",
        "given": "a payroll record",
        "when": "payroll runs",
        "then": f"{name} applies",
        "confidence": "High",
    }


LENS_CARDS = {
    "calculations": [
        _card("Overtime multiplier is 1.5x", "PAYROLL.cbl:50-58", "Calculation", "P0"),
        _card("Deduction cap is 500", "TAXCALC.cbl:20-25", "Calculation"),
    ],
    "validations": [_card("Hours must be 1..80", "PAYROLL.cbl:44-46", "Validation")],
    "lifecycle": [_card("Check record is created for each employee", "PAYROLL.cbl:66-70", "Lifecycle")],
}


def _lens(call) -> dict:  # noqa: ANN001
    lens = next(lens for lens in LENS_CARDS if f":{lens}:" in call.label)
    return {"rules": LENS_CARDS[lens], "coveredAreas": [lens], "injectionSuspects": []}


def _referee(call) -> dict:  # noqa: ANN001
    refs = re.findall(r"ruleRef: (.+)", call.prompt)
    return {
        "verdicts": [
            {"ruleRef": ref, "verdict": "confirmed", "reason": "cited lines implement it"} for ref in refs
        ]
    }


def _bootstrap(call) -> dict:  # noqa: ANN001
    return {"ruleIds": ["RULE-001", "RULE-004"], "rationale": "scaffolding: math core + record creation"}


def _group(call) -> dict:  # noqa: ANN001
    return {
        "groups": [
            {
                "name": "Payroll guards",
                "slug": "payroll-guards",
                "rationale": "guards around payroll math",
                "capability": "payroll/guards",
                "ruleIds": ["RULE-002", "RULE-003"],
            }
        ]
    }


def make_full_stub() -> StubRunner:
    return StubRunner(
        {
            "extract_lens": _lens,
            "referee": _referee,
            "p0_compliance": lambda call: {"p0Justified": True, "faithful": True, "reason": "core pay math"},
            "p0_fidelity": lambda call: {"p0Justified": True, "faithful": True, "reason": "re-derived"},
            "data_objects": lambda call: {
                "dataObjects": [
                    {
                        "name": "Employee",
                        "source": "EMPMAST.cpy:2-13",
                        "fields": [{"name": "EMP-ID", "type": "PIC 9(6)"}],
                        "consumedBy": ["Overtime multiplier is 1.5x"],
                    }
                ]
            },
            "bootstrap_rules": _bootstrap,
            "group_rules": _group,
            "proposal": lambda call: {"content": valid_proposal(_cap(call))},
            "specs": lambda call: {"content": valid_spec(_cap(call))},
            "design": lambda call: {"content": valid_design()},
            "tasks": lambda call: {"content": valid_tasks()},
        }
    )


def _cap(call) -> str:  # noqa: ANN001
    match = CAP_RE.search(call.prompt)
    return match.group(1) if match else "platform/foundation"


def snapshot_files(root: Path) -> set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*")}


def test_full_run_end_to_end(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    stub = make_full_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: stub)
    output = tmp_path / "derived"
    before = snapshot_files(FIXTURE)

    result = CliRunner().invoke(
        app,
        [
            "run",
            str(FIXTURE),
            "--output",
            str(output),
            "--runner",
            "claude",
            "--target-stack",
            "Java 21, Spring Boot 3",
        ],
    )
    assert result.exit_code == 0, result.output
    payload = __import__("json").loads(result.output)
    assert payload["stages"] == {"extract": "done", "group": "done", "propose": "done"}

    # source untouched
    assert snapshot_files(FIXTURE) == before

    # stage A artifacts
    analysis = output / "analysis"
    rules = (analysis / "BUSINESS_RULES.md").read_text(encoding="utf-8")
    assert re.findall(r"^### RULE-\d{3}: ", rules, re.M) == [
        "### RULE-001: ",
        "### RULE-002: ",
        "### RULE-003: ",
        "### RULE-004: ",
    ]
    assert (analysis / "DATA_OBJECTS.md").is_file()

    # stage B: bootstrap first, partition once
    import json

    groupings = json.loads((analysis / "GROUPINGS.json").read_text(encoding="utf-8"))
    assert groupings["groups"][0]["bootstrap"] is True
    assert groupings["groups"][0]["slug"] == "tiny-cobol-setup"
    assigned = [rid for g in groupings["groups"] for rid in g["ruleIds"]]
    assert sorted(assigned) == ["RULE-001", "RULE-002", "RULE-003", "RULE-004"]

    # stage C: two gate-passed changes, bootstrap first (archive/ is not a change)
    changes = output / "openspec" / "changes"
    assert sorted(p.name for p in changes.iterdir() if p.is_dir() and p.name.startswith("derive-")) == [
        "derive-payroll-guards",
        "derive-tiny-cobol-setup",
    ]
    for change in changes.iterdir():
        if not change.is_dir() or not change.name.startswith("derive-"):
            continue
        assert (change / "proposal.md").is_file()
        assert (change / "design.md").is_file()
        assert (change / "tasks.md").is_file()
        assert list((change / "specs").rglob("spec.md"))
    setup_spec = changes / "derive-tiny-cobol-setup" / "specs" / "platform" / "foundation" / "spec.md"
    assert "RULE-001" in setup_spec.read_text(encoding="utf-8")
    # the bootstrap prompts carried the target stack
    assert any("Java 21, Spring Boot 3" in c.prompt for c in stub.calls)

    # report
    report = (output / "PIPELINE_REPORT.md").read_text(encoding="utf-8")
    assert "derive-tiny-cobol-setup" in report and "✅ passed" in report

    # status shows the next command
    status_result = CliRunner().invoke(app, ["status", str(output)])
    assert status_result.exit_code == 0
    assert "openspec apply" in status_result.output


def test_resume_replays_without_new_calls(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    stub = make_full_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: stub)
    output = tmp_path / "derived"
    runner = CliRunner()
    assert runner.invoke(app, ["run", str(FIXTURE), "--output", str(output), "-r", "claude"]).exit_code == 0
    calls_first = len(stub.calls)

    fresh = make_full_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: fresh)
    result = runner.invoke(app, ["run", str(FIXTURE), "--output", str(output), "-r", "claude", "--resume"])
    assert result.exit_code == 0
    assert len(fresh.calls) == 0  # everything replayed or skipped: nothing re-spawned
    assert calls_first > 0


def test_refuses_overwrite_without_resume(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    stub = make_full_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: stub)
    output = tmp_path / "derived"
    runner = CliRunner()
    assert runner.invoke(app, ["run", str(FIXTURE), "--output", str(output), "-r", "claude"]).exit_code == 0
    second = runner.invoke(app, ["run", str(FIXTURE), "--output", str(output), "-r", "claude"])
    assert second.exit_code == 2
    assert "already holds a run" in second.output


def test_template_syntax_in_rules_and_architecture_runs_and_resumes(  # type: ignore[no-untyped-def]
    tmp_path: Path, monkeypatch
) -> None:
    """D3: a mined rule quoting `{{ user.name }}` and a target architecture with Helm's
    `{{ .Values.image }}` render as given; the run completes and so does a resume."""
    cards = {lens: [dict(card) for card in cards] for lens, cards in LENS_CARDS.items()}
    cards["validations"][0]["then"] = "the page greets {{ user.name }}"
    monkeypatch.setitem(globals(), "LENS_CARDS", cards)
    stub = make_full_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: stub)
    architecture = tmp_path / "arch.md"
    architecture.write_text("# Target\nDeployed with Helm: image `{{ .Values.image }}`\n", encoding="utf-8")
    output = tmp_path / "derived"
    args = ["run", str(FIXTURE), "--output", str(output), "-r", "claude"]
    result = CliRunner().invoke(app, [*args, "--target-architecture", str(architecture)])
    assert result.exit_code == 0, result.output
    assert __import__("json").loads(result.output)["stages"] == {
        "extract": "done",
        "group": "done",
        "propose": "done",
    }
    assert any("the page greets {{ user.name }}" in c.prompt for c in stub.calls if c.template == "referee")
    assert any("<<<ARCHITECTURE" in c.prompt and "{{ .Values.image }}" in c.prompt for c in stub.calls)

    resumed = CliRunner().invoke(app, ["resume", str(output), "--json"])
    assert resumed.exit_code == 0, resumed.output
