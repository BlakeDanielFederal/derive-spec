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
            "p0_compliance": lambda call: {  # one batched verdict per card (trim-redundant-extraction-checks)
                "verdicts": [
                    {"ruleRef": ref, "p0Justified": True, "reason": "core pay math"}
                    for ref in call.inputs["rules"]
                ]
            },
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
    # a full run drafts no acts (add-drafted-acts-and-extraction-guards D1)
    assert not any(call.template == "draft_acts" for call in stub.calls)
    assert not (output / "analysis" / "acts.json").exists()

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
    # trim-redundant-extraction-checks (D9): every template used, no repairs, no cost
    assert "### Calls by template" in report
    assert "| `extract_lens` |" in report or "| `extract_module` |" in report
    assert "| 0 | $0.00 |" in report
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


# ---------------------------------------------------------------------------
# run lifecycle and report (fix-review-findings group 7)


def _outage():  # noqa: ANN202
    from derive_spec_v2.runner.base import RunnerResult

    return RunnerResult(1, "", "API Error: Request rejected (429) · session usage limit", 0.0)


def _tree(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): _sha(p) for p in sorted(root.rglob("*")) if p.is_file()}


def _gate_failing_stub() -> StubRunner:
    stub = make_full_stub()
    stub.scripts["specs"] = lambda call: {"content": "# Nothing\n\nNo requirements here.\n"}
    return stub


def test_target_inputs_given_on_resume_apply(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import json

    from derive_spec_v2.state import StateStore

    output = _grouped_run(tmp_path, monkeypatch)
    architecture = tmp_path / "arch.md"
    architecture.write_text("# Target\nHexagonal services behind one gateway.\n", encoding="utf-8")
    stub = make_full_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: stub)
    argv = ["run", str(FIXTURE), "--output", str(output), "--resume", "--json"]
    flags = ["--target-stack", "go", "--target-architecture", str(architecture)]
    result = CliRunner().invoke(app, [*argv, *flags])
    assert result.exit_code == 0, result.output
    changed = [f["message"] for f in json.loads(result.stdout)["findings"] if f["code"] == "W_CONFIG_CHANGED"]
    assert changed == [
        "target stack changed: none → go",
        f"target architecture changed: none → {architecture}",
    ]
    state = StateStore(output).load()
    assert state is not None and state.target is not None
    assert state.target.stack == "go" and state.target.architectureMd == architecture.read_text(
        encoding="utf-8"
    )
    bootstrap = [
        c.prompt
        for c in stub.calls
        if c.template == "proposal" and c.inputs["change"] == "derive-tiny-cobol-setup"
    ]
    assert bootstrap and all("go" in p and "Hexagonal services behind one gateway." in p for p in bootstrap)


def _stopped_at(stage: str, tmp_path: Path, monkeypatch) -> Path:  # type: ignore[no-untyped-def]
    output = tmp_path / "derived"
    cli = CliRunner()
    if stage == "propose":
        return _grouped_run(tmp_path, monkeypatch)
    if stage == "gate":
        monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: _gate_failing_stub())
        result = cli.invoke(app, ["run", str(FIXTURE), "--output", str(output), "-r", "claude"])
        assert result.exit_code == 1, result.output
        return output
    stub = make_full_stub()
    if stage == "extract":
        stub.scripts["extract_lens"] = lambda call: _outage()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: stub)
    result = cli.invoke(app, ["extract", str(FIXTURE), "--output", str(output), "-r", "claude"])
    assert result.exit_code == (2 if stage == "extract" else 0), result.output
    return output


@pytest.mark.parametrize("stage", ["extract", "group", "propose", "gate"])
def test_every_next_step_hint_runs_as_printed(tmp_path: Path, monkeypatch, stage: str) -> None:  # type: ignore[no-untyped-def]
    import json
    import shlex

    output = _stopped_at(stage, tmp_path, monkeypatch)
    cli = CliRunner()
    status = cli.invoke(app, ["status", str(output), "--json"])
    assert status.exit_code == 0, status.output
    hint = json.loads(status.stdout)["next"].split("  #")[0]
    argv = shlex.split(hint)
    assert argv[0] == "ds2" and "--resume" in argv, hint

    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: make_full_stub())
    result = cli.invoke(app, [*argv[1:], "--json"])
    assert result.exit_code in (0, 1), result.output  # never refused (2)
    assert "E_CONFIG" not in {f["code"] for f in json.loads(result.stdout)["findings"]}


def test_force_moves_the_earlier_run_aside_and_starts_clean(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import json

    from derive_spec_v2.models.disposition import DispositionEntry, append_entries
    from derive_spec_v2.state import StateStore

    output = _finished_run(tmp_path, monkeypatch)
    cli = CliRunner()
    append_entries(output, [DispositionEntry(ruleId="RULE-002", disposition="skip", note="run-1 decision")])
    prepared = cli.invoke(app, ["parity", "prepare", str(output), "--json"])
    assert prepared.exit_code in (0, 1), prepared.output
    adapters = output / ".derive-spec" / "parity" / "adapters" / "act.py"
    adapters.write_text(
        adapters.read_text(encoding="utf-8") + "\n# filled in by the operator\n", encoding="utf-8"
    )
    old = StateStore(output).load()
    assert old is not None
    before = _tree(output)

    second = make_full_stub()
    second.scripts["proposal"] = lambda call: {
        "content": valid_proposal(_cap(call)).replace("derived behaviors", "SECOND-RUN behaviors")
    }
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: second)
    result = cli.invoke(
        app, ["run", str(FIXTURE), "--output", str(output), "-r", "claude", "--force", "--json"]
    )
    assert result.exit_code == 0, result.output
    aside = output / ".derive-spec" / "previous" / old.runId
    assert json.loads(result.stdout)["movedAside"] == str(aside)

    moved_prefixes = (
        ".derive-spec/state.json",
        ".derive-spec/journal.jsonl",
        ".derive-spec/dispositions.json",
        "analysis/",
        "PIPELINE_REPORT.md",
        "openspec/INDEX.md",
        "openspec/changes/derive-",
    )
    moved = {
        rel: sha
        for rel, sha in before.items()
        if rel.startswith(moved_prefixes) and not rel.endswith(".lock")
    }
    assert ".derive-spec/dispositions.json" in moved and "openspec/INDEX.md" in moved
    assert {rel: _sha(aside / rel) for rel in moved} == moved  # every moved file keeps its sha256
    stayed = {rel: sha for rel, sha in before.items() if rel.startswith(".derive-spec/parity/")}
    assert stayed and {rel: _sha(output / rel) for rel in stayed} == stayed  # the filled adapters stay
    assert (output / "openspec" / "config.yaml").is_file()

    # the new run drafted for itself: its own propose calls, no earlier answer, no earlier draft
    assert {c.inputs["change"] for c in second.calls if c.phase == "propose"} == {
        "derive-payroll-guards",
        "derive-tiny-cobol-setup",
    }
    assert not (output / ".derive-spec" / "dispositions.json").exists()
    assert not any("run-1 decision" in c.prompt for c in second.calls)
    for change in ("derive-payroll-guards", "derive-tiny-cobol-setup"):
        proposal = output / "openspec" / "changes" / change / "proposal.md"
        assert "SECOND-RUN" in proposal.read_text(encoding="utf-8")

    # a second force onto a taken directory (same-second run ids) gets the -2 suffix
    state = StateStore(output).load()
    assert state is not None
    state.runId = old.runId
    StateStore(output).save(state)
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: make_full_stub())
    again = cli.invoke(
        app, ["run", str(FIXTURE), "--output", str(output), "-r", "claude", "--force", "--json"]
    )
    assert again.exit_code == 0, again.output
    assert json.loads(again.stdout)["movedAside"] == str(
        output / ".derive-spec" / "previous" / f"{old.runId}-2"
    )
    assert {rel: _sha(aside / rel) for rel in moved} == moved  # the first set is untouched


def test_a_re_rendered_report_keeps_the_findings_and_the_call_total(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    stub = _gate_failing_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: stub)
    output = tmp_path / "derived"
    cli = CliRunner()
    result = cli.invoke(app, ["run", str(FIXTURE), "--output", str(output), "-r", "claude"])
    assert result.exit_code == 1, result.output
    assert "E_GATE_FAILED" in result.output

    for again in (["report", str(output)], ["resume", str(output)]):
        rendered = cli.invoke(app, again)
        assert rendered.exit_code in (0, 1), rendered.output
        report = (output / "PIPELINE_REPORT.md").read_text(encoding="utf-8")
        assert "E_GATE_FAILED" in report
        assert f"- runner calls: {len(stub.calls)} " in report
        assert "the run was clean" not in report


def test_an_outage_mid_redraft_leaves_a_run_resume_finishes(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import json

    from derive_spec_v2.models.disposition import DispositionEntry, append_entries
    from derive_spec_v2.state import StateStore

    output = _finished_run(tmp_path, monkeypatch)
    cli = CliRunner()
    append_entries(
        output, [DispositionEntry(ruleId="RULE-002", disposition="change", note="cap the deduction at 600")]
    )
    down = make_full_stub()
    down.scripts["design"] = lambda call: _outage()  # the steered design is a new call: it meets the outage
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: down)
    redraft = cli.invoke(app, ["propose", str(output), "--only", "payroll-guards", "--redraft", "--json"])
    assert redraft.exit_code == 2, redraft.output
    assert "E_RUNNER_UNAVAILABLE" in {f["code"] for f in json.loads(redraft.stdout)["findings"]}

    status = json.loads(cli.invoke(app, ["status", str(output), "--json"]).stdout)
    assert status["stages"]["propose"] != "done"
    assert status["next"] == f"ds2 propose {output} --resume"

    healthy = make_full_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: healthy)
    resumed = cli.invoke(app, ["resume", str(output), "--json"])
    assert resumed.exit_code == 0, resumed.output
    assert healthy.calls and {c.inputs["change"] for c in healthy.calls} == {"derive-payroll-guards"}
    state = StateStore(output).load()
    assert state is not None and state.propose.status.value == "done"
    assert sorted(c.changeId for c in state.propose.changes) == [
        "derive-payroll-guards",
        "derive-tiny-cobol-setup",
    ]


# ---------------------------------------------------------------------------
# legacy lines (add-legacy-reference-in-specs D2, D5, D7)


def _legacy_lines(output: Path) -> dict[str, list[str]]:
    specs = sorted((output / "openspec" / "changes").glob("*/specs/**/spec.md"))
    return {
        spec.parts[spec.parts.index("changes") + 1]: [
            line for line in spec.read_text(encoding="utf-8").splitlines() if line.startswith("**Legacy**:")
        ]
        for spec in specs
    }


def test_a_legacy_redraft_backfills_the_lines_for_free(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import json

    from derive_spec_v2.propose import pipeline

    stamp = pipeline.stamp_legacy
    monkeypatch.setattr(pipeline, "stamp_legacy", lambda text, cards: text)  # a run drafted before the change
    output = _finished_run(tmp_path, monkeypatch)
    assert all(lines == [] for lines in _legacy_lines(output).values())

    monkeypatch.setattr(pipeline, "stamp_legacy", stamp)
    fresh = make_full_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: fresh)
    result = CliRunner().invoke(
        app, ["propose", str(output), "--only", "payroll-guards", "--redraft", "--json"]
    )
    assert result.exit_code == 0, result.output
    assert fresh.calls == []
    state = json.loads((output / ".derive-spec" / "state.json").read_text(encoding="utf-8"))
    last = state["invocations"][-1]
    assert last["calls"] == 0 and last["replayed"] == {"proposal": 1, "specs": 1, "design": 1, "tasks": 1}
    change = next(c for c in state["propose"]["changes"] if c["slug"] == "payroll-guards")
    assert change["status"] == "gate-passed"
    lines = _legacy_lines(output)
    assert lines["derive-payroll-guards"] == [
        "**Legacy**: RULE-002 — `TAXCALC.cbl:20-25`",
        "**Legacy**: RULE-003 — `PAYROLL.cbl:44-46`",
    ]
    assert all(found == [] for change_id, found in lines.items() if change_id != "derive-payroll-guards")


def test_a_legacy_stamped_run_resumes_without_rewriting_a_spec(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    output = _finished_run(tmp_path, monkeypatch)
    specs = sorted((output / "openspec" / "changes").glob("*/specs/**/spec.md"))
    assert specs and all(_legacy_lines(output).values())
    before = {spec: _sha(spec) for spec in specs}
    fresh = make_full_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: fresh)
    resumed = CliRunner().invoke(app, ["resume", str(output), "--json"])
    assert resumed.exit_code == 0, resumed.output
    assert fresh.calls == []
    assert {spec: _sha(spec) for spec in specs} == before


def test_legacy_lines_name_the_acceptance_entries_ranges(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """D5 alternative (c): line and entry are written from the same card, so a run never drifts."""
    from derive_spec_v2.reconcile import citation_ranges, read_entries, requirement_keys
    from derive_spec_v2.spec_grammar import read_line

    cards = {lens: [dict(card) for card in found] for lens, found in LENS_CARDS.items()}
    cards["validations"][0].update(anchor="CHECK-HOURS", alsoCited=["PAYROLL.cbl:44-46", "PAYROLL.cbl:80-84"])
    cards["calculations"][1].update(alsoCited=["TAXCALC.cbl:30-31", "TAXCALC.cbl:30-31"])
    monkeypatch.setitem(globals(), "LENS_CARDS", cards)
    output = _finished_run(tmp_path, monkeypatch)
    prepared = CliRunner().invoke(app, ["parity", "prepare", str(output), "--json"])
    assert prepared.exit_code in (0, 1), prepared.output

    compared = 0
    for change in sorted((output / "openspec" / "changes").glob("derive-*")):
        entries = {
            e.key: e for e in read_entries((change / "tests" / "acceptance.md").read_text(encoding="utf-8"))
        }
        for spec in change.glob("specs/**/spec.md"):
            refs = [ref for line in spec.read_text(encoding="utf-8").splitlines() if (ref := read_line(line))]
            for ref in refs:
                entry = entries[ref.key]
                line_ranges = {r for span in ref.ranges for r in citation_ranges(span)}
                entry_ranges = set(citation_ranges(f"{entry.citation}; {entry.also_cited}"))
                assert line_ranges == entry_ranges, ref.line
                assert ref.anchor == entry.anchor
                compared += 1
            names = [
                line for line in spec.read_text(encoding="utf-8").splitlines() if line.startswith("### ")
            ]
            assert len(refs) == sum(len(requirement_keys(name)) for name in names)
    assert compared == 4
    assert "**Legacy**: RULE-003 — `PAYROLL.cbl:44-46` in `CHECK-HOURS`; also cited `PAYROLL.cbl:80-84`" in {
        ref.line
        for change in (output / "openspec" / "changes").glob("derive-*")
        for spec in change.glob("specs/**/spec.md")
        for ref in (read_line(line) for line in spec.read_text(encoding="utf-8").splitlines())
        if ref
    }
