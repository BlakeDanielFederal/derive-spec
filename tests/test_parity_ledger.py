"""The test-first ledger (add-test-first-port-closure D4–D7): parse, render, prove, generate, merge."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from derive_spec_v2.findings import CODES
from derive_spec_v2.parity.ledger import (
    HEADER,
    ORPHAN_MARK,
    LedgerError,
    Row,
    generated_rows,
    merge,
    parse_ledger,
    render_ledger,
)
from derive_spec_v2.reconcile import read_requirements

SPEC = """# Spec Delta

## ADDED Requirements

### Requirement: Login rejects a blank email (RULE-033)
The system SHALL reject it.

#### Scenario: Blank email on login
- **WHEN** x
- **THEN** y

#### Scenario: Null email on login
- **WHEN** x
- **THEN** y

### Requirement: Envelope and image (RULE-017, RULE-039)
Text.

#### Scenario: Body without user envelope
- **WHEN** x
- **THEN** y

### Requirement: No scenario yet (RULE-050)
Text only.

### Requirement: Not a port requirement
Keyless.

#### Scenario: Ignored
- **WHEN** x
- **THEN** y
"""


def test_read_requirements_lists_scenarios_in_order() -> None:
    reqs = read_requirements(SPEC, "specs/cap/spec.md")
    assert reqs[0].scenarios == ("Blank email on login", "Null email on login")
    assert reqs[1].keys == ("RULE-017", "RULE-039") and reqs[1].scenarios == ("Body without user envelope",)
    assert reqs[2].scenarios == ()
    assert reqs[3].keys == () and reqs[3].scenarios == ("Ignored",)
    # the block text and keys are what they were before scenarios were listed
    assert reqs[0].text.startswith("### Requirement: Login rejects a blank email (RULE-033)")


def test_scenarios_inside_a_fence_are_not_listed() -> None:
    text = SPEC.replace(
        "#### Scenario: Null email on login",
        "```\n#### Scenario: Fenced\n```\n#### Scenario: Null email on login",
    )
    assert read_requirements(text)[0].scenarios == ("Blank email on login", "Null email on login")


def _change(tmp_path: Path) -> Path:
    change = tmp_path / "change"
    (change / "specs" / "cap").mkdir(parents=True)
    (change / "specs" / "cap" / "spec.md").write_text(SPEC, encoding="utf-8")
    return change


def test_generated_rows_one_per_key_per_scenario(tmp_path: Path) -> None:
    rows = generated_rows(_change(tmp_path))
    assert [(r.key, r.scenario) for r in rows] == [
        ("RULE-033", "Blank email on login"),
        ("RULE-033", "Null email on login"),
        ("RULE-017", "Body without user envelope"),
        ("RULE-039", "Body without user envelope"),
        ("RULE-050", ""),  # a keyed requirement with no scenario still gets a row
    ]
    assert all(r.state == "red" and not r.filled and r.open and not r.proven for r in rows)
    assert rows[0].requirement == "Login rejects a blank email (RULE-033)"


def test_generated_rows_without_specs(tmp_path: Path) -> None:
    assert generated_rows(tmp_path / "nothing") == []


def test_render_parse_round_trip(tmp_path: Path) -> None:
    rows = generated_rows(_change(tmp_path))
    filled = [
        rows[0].__class__(
            **{
                **rows[0].__dict__,
                "test_file": "tests/test_login.py",
                "test_name": "test_blank",
                "state": "green",
                "proof": "pytest tests/test_login.py::test_blank -q",
            }
        ),
        *rows[1:],
        Row(
            "RULE-099",
            "Gone (RULE-099)",
            "Old | pipe",
            "t.py",
            "test_old",
            "n/a",
            "make check",
            orphaned=True,
        ),
    ]
    text = render_ledger("derive-x", filled)
    assert "# Test plan — derive-x" in text
    assert "| " + " | ".join(HEADER) + " |" in text
    assert text.count(ORPHAN_MARK) == 1 and "Old \\| pipe" in text
    back = parse_ledger(text)
    assert [(r.key, r.scenario, r.test_file, r.test_name, r.state, r.proof, r.orphaned) for r in back] == [
        (r.key, r.scenario, r.test_file, r.test_name, r.state, r.proof, r.orphaned) for r in filled
    ]
    first = next(i for i, ln in enumerate(text.splitlines()) if ln.startswith("| RULE-033 | Login"))
    assert back[0].line == first + 1 and "| green | pytest tests/test_login.py::test_blank -q |" in text
    assert back[-1].scenario == "Old | pipe"


@pytest.mark.parametrize(
    ("row", "proven", "open_"),
    [
        (Row("RULE-001", "r", "s", state="green", proof="pytest -q"), True, False),
        (Row("RULE-001", "r", "s", state="n/a", proof="openspec validate --strict"), True, False),
        (Row("RULE-001", "r", "s", state="green", proof=""), False, True),  # D5: no proof, no credit
        (Row("RULE-001", "r", "s", state="green", proof="   "), False, True),
        (Row("RULE-001", "r", "s", state="red", proof="pytest -q"), False, True),
        (Row("RULE-001", "r", "s"), False, True),
        (Row("RULE-001", "r", "s", state="green", proof="pytest -q", orphaned=True), False, False),
    ],
)
def test_the_proof_rule(row: Row, proven: bool, open_: bool) -> None:
    assert (row.proven, row.open) == (proven, open_)


def _table(*rows: str, header: str = "| " + " | ".join(HEADER) + " |") -> str:
    return "\n".join(["# Test plan — x", "", header, "|---|---|---|---|---|---|---|", *rows]) + "\n"


def test_parse_errors_name_the_line() -> None:
    with pytest.raises(LedgerError) as bad_header:
        parse_ledger(_table(header="| Key | Requirement | Scenario | Test | State | Proof |"))
    assert bad_header.value.line == 3 and "columns" in bad_header.value.reason
    with pytest.raises(LedgerError) as bad_count:
        parse_ledger(_table("| RULE-001 | r | s | t | n | red |"))
    assert bad_count.value.line == 5 and "cells" in bad_count.value.reason
    with pytest.raises(LedgerError) as bad_state:
        parse_ledger(_table("| RULE-001 | r | s | t | n | grean | p |"))
    assert bad_state.value.line == 5 and "grean" in bad_state.value.reason
    with pytest.raises(LedgerError) as bad_key:
        parse_ledger(_table("| RULE_001 | r | s | t | n | red | p |"))
    assert "evidence key" in bad_key.value.reason
    assert parse_ledger("# Test plan — x\n\nno table here\n") == []
    assert parse_ledger(_table("| derive-x/h2 | r | s |  |  | red |  |"))[0].key == "derive-x/h2"


def test_merge_keeps_filled_rows_appends_new_and_orphans_vanished(tmp_path: Path) -> None:
    change = _change(tmp_path)
    before = generated_rows(change)
    filled = Row(*before[0].__dict__.values())
    filled = Row(
        filled.key,
        filled.requirement,
        filled.scenario,
        "tests/t.py",
        "test_a",
        "green",
        "pytest -q",
        False,
        7,
    )
    vanished_filled = Row(
        "RULE-033",
        "Login rejects a blank email (RULE-033)",
        "Renamed since",
        "tests/t.py",
        "test_old",
        "green",
        "pytest -q",
        False,
        9,
    )
    vanished_empty = Row("RULE-050", "No scenario yet (RULE-050)", "Was here", line=10)
    merged = merge([filled, vanished_filled, vanished_empty, *before[1:]], before)
    by = {(r.key, r.scenario): r for r in merged}
    kept = by[("RULE-033", "Blank email on login")]
    assert (kept.test_file, kept.test_name, kept.state, kept.proof, kept.orphaned) == (
        "tests/t.py",
        "test_a",
        "green",
        "pytest -q",
        False,
    )
    assert by[("RULE-033", "Renamed since")].orphaned is True  # filled, so kept
    assert ("RULE-050", "Was here") not in by  # never filled, so dropped
    assert by[("RULE-050", "")].state == "red"  # the current scenario-less row
    assert [r.identity for r in merged[: len(before)]] == [r.identity for r in before]  # spec order first

    # a scenario that comes back un-orphans its row
    again = merge(
        merged, [*before, Row("RULE-033", "Login rejects a blank email (RULE-033)", "Renamed since")]
    )
    assert {(r.key, r.scenario): r for r in again}[("RULE-033", "Renamed since")].orphaned is False


def test_merge_takes_the_requirement_name_from_the_spec() -> None:
    old = Row("RULE-001", "Old name (RULE-001)", "s", "t.py", "test_s", "green", "pytest -q")
    new = Row("RULE-001", "New name (RULE-001)", "s")
    assert merge([old], [new])[0].requirement == "New name (RULE-001)"


def test_the_codes_are_registered() -> None:
    for code in ("W_TESTPLAN_OPEN", "W_TESTPLAN_ORPHAN", "E_TESTPLAN"):
        assert code in CODES and CODES[code]


# ---------------------------------------------------------------------------
# prepare writes and merges the ledger — run and target (D7, D8)


def prove_all(workspace: Path, proof: str = "pytest -q") -> None:
    """Fill every ledger row under the workspace's changes as green with a proof command."""
    for ledger in (workspace / "openspec" / "changes").rglob("test-plan.md"):
        rows = parse_ledger(ledger.read_text(encoding="utf-8"))
        filled = [
            Row(
                r.key,
                r.requirement,
                r.scenario,
                "tests/test_port.py",
                f"test_{r.key.replace('-', '_')}",
                "green",
                proof,
            )
            for r in rows
        ]
        ledger.write_text(render_ledger(ledger.parent.parent.name, filled), encoding="utf-8")


def _sha(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_prepare_writes_the_ledger_beside_the_acceptance_file(tmp_path: Path) -> None:
    from test_handoff import make_run

    from derive_spec_v2.parity import load_run, prepare

    run = make_run(tmp_path, failed=False, prepared=False)
    ctx, findings = load_run(run)
    assert ctx is not None and not findings
    result = prepare(ctx)
    ledger = run / "openspec" / "changes" / "derive-setup" / "tests" / "test-plan.md"
    assert ledger in result.written and not [f for f in result.findings if f.level == "error"]
    rows = parse_ledger(ledger.read_text(encoding="utf-8"))
    assert [(r.key, r.scenario, r.state) for r in rows] == [("RULE-001", "It behaves", "red")]
    assert "# Test plan — derive-setup" in ledger.read_text(encoding="utf-8")
    # a second prepare with nothing changed writes nothing new
    again = prepare(ctx)
    assert ledger not in again.written


def test_prepare_keeps_a_handed_off_ledger_and_an_unparseable_one(tmp_path: Path, fake) -> None:  # type: ignore[no-untyped-def]
    from test_reconcile import handed_off

    from derive_spec_v2.parity import load_run, prepare

    run, _target = handed_off(tmp_path)  # derive-setup and derive-alpha exported: frozen in the run
    setup_ledger = run / "openspec" / "changes" / "derive-setup" / "tests" / "test-plan.md"
    # a third, never-exported change whose ledger was hand-mangled
    beta = run / "openspec" / "changes" / "derive-beta"
    from test_handoff import _artifacts

    _artifacts(beta, "beta", "RULE-002")
    beta_ledger = beta / "tests" / "test-plan.md"
    beta_ledger.parent.mkdir(parents=True, exist_ok=True)
    beta_ledger.write_text(_table("| RULE-002 | r | s | t | n | grean | p |"), encoding="utf-8")
    state_file = run / ".derive-spec" / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8"))
    state["propose"]["changes"].append(
        {**state["propose"]["changes"][1], "slug": "beta", "changeId": "derive-beta", "status": "gate-passed"}
    )
    state_file.write_text(json.dumps(state), encoding="utf-8")
    groupings = run / "analysis" / "GROUPINGS.json"
    data = json.loads(groupings.read_text(encoding="utf-8"))
    data["groups"].append({**data["groups"][1], "slug": "beta", "name": "Beta", "ruleIds": ["RULE-002"]})
    groupings.write_text(json.dumps(data), encoding="utf-8")

    before = (_sha(setup_ledger), _sha(beta_ledger))
    ctx, findings = load_run(run)
    assert ctx is not None, [f.render() for f in findings]
    result = prepare(ctx)
    assert (_sha(setup_ledger), _sha(beta_ledger)) == before
    errors = [f for f in result.findings if f.code == "E_TESTPLAN"]
    assert len(errors) == 1 and "derive-beta" in errors[0].message and "grean" in errors[0].message
    assert (beta / "parity" / "scenarios.json") in result.written  # the rest of the change still goes out
    assert str(beta_ledger) in result.kept


def test_prepare_over_a_target_merges_and_creates_ledgers(tmp_path: Path, fake) -> None:  # type: ignore[no-untyped-def]
    from test_reconcile import _req, handed_off
    from typer.testing import CliRunner

    from derive_spec_v2.cli import app
    from derive_spec_v2.textio import write_text_atomic

    run, target = handed_off(tmp_path)
    changes = target / "openspec" / "changes"
    ledger = changes / "derive-setup" / "tests" / "test-plan.md"
    rows = parse_ledger(ledger.read_text(encoding="utf-8"))
    filled = Row(
        rows[0].key, rows[0].requirement, rows[0].scenario, "tests/t.py", "test_it", "green", "pytest -q"
    )
    ledger.write_text(render_ledger("derive-setup", [filled]), encoding="utf-8")
    # a new scenario in the spec, a hand-written change with no ledger, an archived change with none
    spec = changes / "derive-setup" / "specs" / "platform" / "foundation" / "spec.md"
    spec.write_text(
        spec.read_text(encoding="utf-8") + "\n#### Scenario: Added later\n- **WHEN** a\n- **THEN** b\n",
        "utf-8",
    )
    hand = changes / "derive-hand"
    write_text_atomic(hand / ".openspec.yaml", "schema: legacy-port\ncreated: 2026-11-08\n")
    write_text_atomic(
        hand / "specs" / "cap" / "spec.md", "## ADDED Requirements\n\n" + _req("New (derive-hand/h1)")
    )
    write_text_atomic(
        hand / "tests" / "acceptance.md",
        "## derive-hand/h1 — b\n\nGiven: g\nWhen: w\nThen: t\n\n"
        "Edge cases: none\nCitation: `modA/core.py:1-3`\n",
    )
    (changes / "archive").mkdir(exist_ok=True)
    (changes / "derive-alpha").rename(changes / "archive" / "2026-11-08-derive-alpha")
    (changes / "archive" / "2026-11-08-derive-alpha" / "tests" / "test-plan.md").unlink()

    result = CliRunner().invoke(app, ["parity", "prepare", str(target), "--json"])
    assert result.exit_code == 0, result.output
    merged = {(r.key, r.scenario): r for r in parse_ledger(ledger.read_text(encoding="utf-8"))}
    kept = merged[("RULE-001", "It behaves")]
    assert (kept.test_file, kept.test_name, kept.state, kept.proof) == (
        "tests/t.py",
        "test_it",
        "green",
        "pytest -q",
    )
    assert merged[("RULE-001", "Added later")].state == "red"
    hand_rows = parse_ledger((hand / "tests" / "test-plan.md").read_text(encoding="utf-8"))
    assert [(r.key, r.scenario) for r in hand_rows] == [("derive-hand/h1", "It behaves")]
    assert not (changes / "archive" / "2026-11-08-derive-alpha" / "tests" / "test-plan.md").exists()
    # the run's frozen copy is untouched
    assert (
        parse_ledger(
            (run / "openspec" / "changes" / "derive-setup" / "tests" / "test-plan.md").read_text("utf-8")
        )[0].state
        == "red"
    )


# ---------------------------------------------------------------------------
# status reports closure over both kinds of evidence (D5, D6)


def _closed_target(tmp_path):  # noqa: ANN001, ANN202
    from test_reconcile import _record, _verdict, handed_off

    run, target = handed_off(tmp_path)
    assert _record(target, [_verdict("RULE-001"), _verdict("RULE-002", "derive-alpha")]).exit_code == 0
    return run, target


def test_status_parity_done_tests_open(tmp_path: Path, fake) -> None:  # type: ignore[no-untyped-def]
    from test_reconcile import _status

    _run, target = _closed_target(tmp_path)
    result, status = _status(target)
    assert result.exit_code == 1 and status["missing"] == 0
    setup = next(c for c in status["changes"] if c["change"] == "derive-setup")
    assert setup["missing"] == [] and setup["closed"] is False
    assert setup["tests"] == {
        "rows": 1,
        "proven": 0,
        "red": 1,
        "unproven": 0,
        "orphaned": 0,
        "keysWithoutRows": [],
        "open": 1,
    }
    opens = [f for f in status["findings"] if f["code"] == "W_TESTPLAN_OPEN"]
    assert sorted(f["element"] for f in opens) == ["RULE-001", "RULE-002"]
    assert not [f for f in status["findings"] if f["code"] == "W_PARITY_MISSING"]


def test_status_green_without_proof_stays_open(tmp_path: Path, fake) -> None:  # type: ignore[no-untyped-def]
    from test_reconcile import _status

    _run, target = _closed_target(tmp_path)
    prove_all(target, proof="")  # green, no command
    result, status = _status(target)
    assert result.exit_code == 1
    setup = next(c for c in status["changes"] if c["change"] == "derive-setup")
    assert setup["tests"]["unproven"] == 1 and setup["tests"]["proven"] == 0 and setup["closed"] is False


def test_status_both_kinds_complete_closes(tmp_path: Path, fake) -> None:  # type: ignore[no-untyped-def]
    from test_reconcile import _status

    _run, target = _closed_target(tmp_path)
    prove_all(target)
    result, status = _status(target)
    assert result.exit_code == 0, result.output
    assert all(c["closed"] for c in status["changes"])
    assert not [f for f in status["findings"] if f["code"].startswith("W_TESTPLAN")]
    # an n/a row with a mechanical check as its proof counts too
    ledger = target / "openspec" / "changes" / "derive-setup" / "tests" / "test-plan.md"
    rows = parse_ledger(ledger.read_text(encoding="utf-8"))
    ledger.write_text(
        render_ledger(
            "derive-setup",
            [
                Row(
                    rows[0].key,
                    rows[0].requirement,
                    rows[0].scenario,
                    "",
                    "",
                    "n/a",
                    "openspec validate --strict",
                )
            ],
        ),
        encoding="utf-8",
    )
    result, status = _status(target)
    assert (
        result.exit_code == 0
        and next(c for c in status["changes"] if c["change"] == "derive-setup")["closed"]
    )


def test_status_without_a_ledger_reports_every_key_rowless(tmp_path: Path, fake) -> None:  # type: ignore[no-untyped-def]
    from test_reconcile import _status

    _run, target = _closed_target(tmp_path)  # a target still on schema version 1: no ledgers
    for ledger in (target / "openspec" / "changes").rglob("test-plan.md"):
        ledger.unlink()
    result, status = _status(target)
    assert result.exit_code == 1 and status["missing"] == 0
    setup = next(c for c in status["changes"] if c["change"] == "derive-setup")
    assert setup["tests"]["rows"] == 0 and setup["tests"]["keysWithoutRows"] == ["RULE-001"]
    assert setup["covered"] == 1 and setup["closed"] is False
    assert sorted(f["element"] for f in status["findings"] if f["code"] == "W_TESTPLAN_OPEN") == [
        "RULE-001",
        "RULE-002",
    ]


def test_status_refuses_an_unreadable_ledger(tmp_path: Path, fake) -> None:  # type: ignore[no-untyped-def]
    from test_reconcile import _status

    _run, target = _closed_target(tmp_path)
    ledger = target / "openspec" / "changes" / "derive-setup" / "tests" / "test-plan.md"
    ledger.write_text(ledger.read_text(encoding="utf-8").replace("| red |", "| grean |"), encoding="utf-8")
    result, status = _status(target)
    assert result.exit_code == 2
    finding = status["findings"][0]
    assert (
        finding["code"] == "E_TESTPLAN"
        and "grean" in finding["message"]
        and "test-plan.md" in finding["where"]
    )
    assert "line" in finding["message"]


def test_status_orphans_are_warned_and_never_counted(tmp_path: Path, fake) -> None:  # type: ignore[no-untyped-def]
    from test_reconcile import _status

    _run, target = _closed_target(tmp_path)
    prove_all(target)
    ledger = target / "openspec" / "changes" / "derive-setup" / "tests" / "test-plan.md"
    rows = parse_ledger(ledger.read_text(encoding="utf-8"))
    orphan = Row(
        "RULE-001",
        rows[0].requirement,
        "Renamed since",
        "t.py",
        "test_old",
        "green",
        "pytest -q",
        orphaned=True,
    )
    ledger.write_text(render_ledger("derive-setup", [*rows, orphan]), encoding="utf-8")
    result, status = _status(target)
    assert result.exit_code == 1  # the warning
    setup = next(c for c in status["changes"] if c["change"] == "derive-setup")
    assert setup["tests"]["orphaned"] == 1 and setup["tests"]["proven"] == 1 and setup["closed"] is True
    orphans = [f for f in status["findings"] if f["code"] == "W_TESTPLAN_ORPHAN"]
    assert len(orphans) == 1 and orphans[0]["element"] == "RULE-001: Renamed since"


def test_status_spawns_no_process(tmp_path: Path, fake, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import subprocess

    from test_reconcile import _status

    _run, target = _closed_target(tmp_path)
    prove_all(target, proof="pytest -q")
    before = {p: _sha(p) for p in target.rglob("*") if p.is_file()}

    def boom(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        raise AssertionError(f"status spawned a process: {args}")

    monkeypatch.setattr(subprocess, "run", boom)
    monkeypatch.setattr(subprocess, "Popen", boom)
    result, _status_payload = _status(target)
    assert result.exit_code == 0, result.output
    assert {p: _sha(p) for p in target.rglob("*") if p.is_file()} == before
