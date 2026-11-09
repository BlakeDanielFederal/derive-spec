"""PIPELINE_REPORT.md from recorded state: findings, totals, coverage gaps, target line."""

from __future__ import annotations

from derive_spec_v2.findings import error, warning
from derive_spec_v2.models.rules import CoverageGaps, RuleCatalog
from derive_spec_v2.models.state import InvocationRecord, RunStateDoc, TargetInput
from derive_spec_v2.report import render_report


def _state(**fields: object) -> RunStateDoc:
    return RunStateDoc.model_validate(
        {
            "runId": "run-x",
            "created": "2026-11-08T00:00:00+00:00",
            "system": "s",
            "source": "/src",
            "outputDir": "/out",
            **fields,
        }
    )


def _render(state: RunStateDoc | None = None, catalog: RuleCatalog | None = None) -> str:
    return render_report(state=state or _state(), catalog=catalog, groupings=None)


def _line(text: str, prefix: str) -> str | None:
    return next((line for line in text.splitlines() if line.startswith(prefix)), None)


def _gaps(**coverage: list[str]) -> RuleCatalog:
    return RuleCatalog(system="s", mode="lenses", coverage=CoverageGaps(**coverage))


def test_a_p0_only_gap_shows_the_coverage_line_naming_both_rules() -> None:
    catalog = _gaps(p0Unjudged=["Overtime multiplier is 1.5x", "Deduction cap is 500"])
    line = _line(_render(catalog=catalog), "- coverage gaps:")
    assert line is not None and "2 P0 unjudged" in line
    assert "Overtime multiplier is 1.5x" in line and "Deduction cap is 500" in line


def test_a_dropped_module_gap_shows_the_coverage_line() -> None:
    line = _line(_render(catalog=_gaps(droppedModules=["legacy/batch"])), "- coverage gaps:")
    assert line is not None and "1 dropped" in line and "legacy/batch" in line


def test_no_gap_no_coverage_line() -> None:
    assert _line(_render(catalog=_gaps()), "- coverage gaps:") is None


def test_an_architecture_without_a_stack_is_named_on_the_target_line() -> None:
    line = _line(_render(_state(target=TargetInput(architectureMd="# Target\n"))), "- target:")
    assert line is not None and "architecture document was given" in line and "not specified" not in line


def test_the_target_line_names_the_stack_and_the_architecture() -> None:
    both = _line(_render(_state(target=TargetInput(stack="go", architectureMd="# A\n"))), "- target:")
    assert both is not None and "go" in both and "architecture document was given" in both
    stack = _line(_render(_state(target=TargetInput(stack="go"))), "- target:")
    assert stack == "- target: go"
    for state in (_state(), _state(target=TargetInput())):
        assert "target-agnostic" in (_line(_render(state), "- target:") or "")


def test_the_report_shows_the_runs_call_total() -> None:
    assert "- runner calls: 32 " in _render(_state(calls=32))


def _invocation(*findings: object, calls: int = 3) -> InvocationRecord:
    return InvocationRecord(
        command="run", at="2026-11-08T00:00:00+00:00", calls=calls, findings=[f.to_dict() for f in findings]
    )


def test_the_run_is_clean_only_when_no_recorded_invocation_reported_a_finding() -> None:
    clean = _render(_state(invocations=[_invocation(), _invocation()]))
    assert "None — the run was clean." in clean

    unrecorded = _render(_state())  # a state written before invocations were recorded
    assert "the run was clean" not in unrecorded and "None recorded" in unrecorded

    gate = error("E_GATE_FAILED", "derive-x: the gate still fails", element="derive-x")
    later = warning("W_CONFIG_CHANGED", "model changed: a → b")
    reported = _render(_state(invocations=[_invocation(gate, calls=32), _invocation(), _invocation(later)]))
    assert "the run was clean" not in reported
    assert "ERROR E_GATE_FAILED [derive-x]: derive-x: the gate still fails" in reported
    assert "WARNING W_CONFIG_CHANGED: model changed: a → b" in reported
    assert "`ds2 run` at 2026-11-08T00:00:00+00:00 (32 runner call(s))" in reported


# -- trim-redundant-extraction-checks (D9): calls by template


def test_the_report_shows_calls_by_template() -> None:
    state = _state(
        invocations=[InvocationRecord(command="extract", at="t", calls=3, replayed={"referee": 2})]
    )
    text = render_report(
        state=state,
        catalog=None,
        groupings=None,
        by_template={
            "p0_fidelity": {
                "calls": 2,
                "replayed": 0,
                "repaired": 1,
                "costUsd": 0.38,
                "topErrors": ["reason"],
            },
            "referee": {"calls": 0, "replayed": 2, "repaired": 0, "costUsd": 0.0, "topErrors": []},
        },
    )
    assert "### Calls by template" in text
    assert "| `p0_fidelity` | 2 | 0 | 1 | $0.38 | reason |" in text
    assert "| `referee` | 0 | 2 | 0 | $0.00 | — |" in text
    assert "### Calls by template" not in _render()  # nothing journaled, no table


def test_the_extraction_section_names_the_costly_validator() -> None:
    state = _state(extract={"status": "done", "counts": {"confirmed": 3, "shards": 3}, "mode": "lenses"})
    text = render_report(
        state=state,
        catalog=None,
        groupings=None,
        by_template={
            "extract_lens": {
                "calls": 6,
                "replayed": 0,
                "repaired": 4,
                "costUsd": 2.9,
                "topErrors": ["rules/0/source"],
                "phase": "extract",
            },
            "specs": {
                "calls": 9,
                "replayed": 0,
                "repaired": 2,
                "costUsd": 1.7,
                "topErrors": ["content"],
                "phase": "propose",
            },
        },
    )
    extraction = text.split("## Extraction", 1)[1].split("## ", 1)[0]
    assert "- repaired calls: 4 (top schema errors: rules/0/source)" in extraction  # extract phase only
