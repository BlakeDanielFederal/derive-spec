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
            "specs": lambda call: {"content": valid_spec(_cap(call), call.inputs["rules"])},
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


# ---------------------------------------------------------------------------
# drafting over a finished or half-finished run (fix-review-findings group 6)


def _finished_run(tmp_path: Path, monkeypatch) -> Path:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: make_full_stub())
    output = tmp_path / "derived"
    result = CliRunner().invoke(app, ["run", str(FIXTURE), "--output", str(output), "-r", "claude"])
    assert result.exit_code == 0, result.output
    return output


def _grouped_run(tmp_path: Path, monkeypatch) -> Path:  # type: ignore[no-untyped-def]
    """Extracted and grouped, nothing proposed yet."""
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: make_full_stub())
    output = tmp_path / "derived"
    cli = CliRunner()
    extracted = cli.invoke(app, ["extract", str(FIXTURE), "--output", str(output), "-r", "claude"])
    assert extracted.exit_code == 0, extracted.output
    grouped = cli.invoke(app, ["group", str(output), "--resume"])
    assert grouped.exit_code == 0, grouped.output
    return output


def _sha(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_only_with_a_mistyped_slug_writes_nothing(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import json

    output = _finished_run(tmp_path, monkeypatch)
    state, config = output / ".derive-spec" / "state.json", output / "openspec" / "config.yaml"
    before = (_sha(state), _sha(config))
    for extra in ([], ["--redraft"]):
        result = CliRunner().invoke(
            app, ["propose", str(output), "--only", "no-such-group", "--resume", *extra, "--json"]
        )
        assert result.exit_code == 2, result.output
        findings = json.loads(result.output)["findings"]
        assert any(f["code"] == "E_CONFIG" and "no-such-group" in f["message"] for f in findings)
        assert (_sha(state), _sha(config)) == before


def test_only_keeps_the_other_change_through_the_cli(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from derive_spec_v2.state import StateStore

    output = _finished_run(tmp_path, monkeypatch)
    before = {c.changeId: c.model_dump() for c in StateStore(output).load().propose.changes}
    result = CliRunner().invoke(app, ["propose", str(output), "--only", "payroll-guards", "--resume"])
    assert result.exit_code == 0, result.output
    after = {c.changeId: c.model_dump() for c in StateStore(output).load().propose.changes}
    assert after == before


def test_only_on_an_unproposed_run_then_resume_drafts_the_rest(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from derive_spec_v2.state import StateStore

    output = _grouped_run(tmp_path, monkeypatch)
    cli = CliRunner()
    only = cli.invoke(app, ["propose", str(output), "--only", "payroll-guards", "--resume"])
    assert only.exit_code == 0, only.output
    state = StateStore(output).load()
    assert state.propose.status.value != "done"
    assert [c.changeId for c in state.propose.changes] == ["derive-payroll-guards"]

    rest = make_full_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: rest)
    resumed = cli.invoke(app, ["resume", str(output), "--json"])
    assert resumed.exit_code == 0, resumed.output
    assert {c.inputs["change"] for c in rest.calls} == {"derive-tiny-cobol-setup"}
    state = StateStore(output).load()
    assert state.propose.status.value == "done"
    assert sorted(c.changeId for c in state.propose.changes) == [
        "derive-payroll-guards",
        "derive-tiny-cobol-setup",
    ]


def test_propose_keeps_the_parity_declaration(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import json

    import yaml

    output = _finished_run(tmp_path, monkeypatch)
    cli = CliRunner()
    declared = cli.invoke(app, ["parity", "prepare", str(output), "--interface", "http", "--json"])
    assert declared.exit_code in (0, 1), declared.output
    harness = output / ".derive-spec" / "parity" / "harness.py"
    http_harness = harness.read_bytes()

    redraft = cli.invoke(app, ["propose", str(output), "--only", "payroll-guards", "--redraft", "--json"])
    assert redraft.exit_code == 0, redraft.output
    config = yaml.safe_load((output / "openspec" / "config.yaml").read_text(encoding="utf-8"))
    assert config["parity"]["interface"] == "http"

    again = cli.invoke(app, ["parity", "prepare", str(output), "--json"])
    assert again.exit_code in (0, 1), again.output
    assert json.loads(again.output)["interface"] == "http"
    assert harness.read_bytes() == http_harness


def test_redrafting_in_a_copied_run_makes_no_call(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import shutil

    output = _finished_run(tmp_path, monkeypatch)
    copied = tmp_path / "copied"
    shutil.copytree(output, copied)
    fresh = make_full_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: fresh)
    result = CliRunner().invoke(
        app, ["propose", str(copied), "--only", "payroll-guards", "--redraft", "--json"]
    )
    assert result.exit_code == 0, result.output
    assert fresh.calls == []


def test_a_group_with_every_rule_skipped_is_out_of_scope(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import json

    from derive_spec_v2.models.disposition import DispositionEntry, append_entries

    output = _grouped_run(tmp_path, monkeypatch)
    append_entries(
        output,
        [
            DispositionEntry(ruleId=rid, disposition="skip", note="the printer is retired")
            for rid in ("RULE-002", "RULE-003")  # payroll-guards
        ],
    )
    cli = CliRunner()
    result = cli.invoke(app, ["propose", str(output), "--resume", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["outOfScope"] == ["payroll-guards"]
    assert [c["id"] for c in payload["changes"]] == ["derive-tiny-cobol-setup"]
    assert not (output / "openspec" / "changes" / "derive-payroll-guards").exists()

    assert cli.invoke(app, ["report", str(output)]).exit_code == 0
    report = (output / "PIPELINE_REPORT.md").read_text(encoding="utf-8")
    out_of_scope = report[report.index("## Out of scope") :]
    assert "`payroll-guards`" in out_of_scope.split("\n## ")[0]
