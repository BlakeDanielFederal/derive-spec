"""The test-first ledger (add-test-first-port-closure D4–D7): parse, render, prove, generate, merge."""

from __future__ import annotations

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
