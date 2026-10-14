import json
from pathlib import Path

import pytest

from derive_spec.render.openspec import render_baseline, render_change
from derive_spec.render.traceability import build as build_trace
from derive_spec.store import Ledger, upsert_statement
from derive_spec.workspace import Workspace

from .conftest import FIXTURE


def make_ws(tmp_path: Path) -> Workspace:
    ws = Workspace(tmp_path)
    ws.state.mkdir(parents=True)
    return ws


ST = {
    "id": "ORD-001",
    "module": "order",
    "feature_package": "place-order",
    "kind": "validation",
    "title": "Quantity limit",
    "requirement": 'The system SHALL reject an order whose quantity exceeds 100, with the message "too many".',
    "scenarios": [
        {
            "name": "Quantity over limit",
            "when": "a customer places an order with a quantity above 100",
            "then": 'the system rejects the order with the message "too many"',
        }
    ],
    "evidence": [
        {
            "file": "src/main/java/com/acme/shop/service/impl/OrderServiceImpl.java",
            "start_line": 64,
            "end_line": 65,
            "symbol": "OrderServiceImpl#placeOrder",
            "anchors": ["if (qty > Limits.MAX_QTY)"],
            "analysis_ref": {"kind": "cfg", "ids": ["111669149794"]},
        }
    ],
    "gaps": ["Are partner-channel orders also capped at 100?"],
}
PURPOSE = "Defines how an order is accepted or rejected when a customer places it."


def test_change_render_deterministic(tmp_path):
    first = render_change(tmp_path, "order", "place-order", PURPOSE, [ST], [])
    second = render_change(tmp_path, "order", "place-order", PURPOSE, [ST], [])
    assert first == second
    spec = (
        tmp_path / "openspec/changes/derive-order-place-order/specs/order/place-order/spec.md"
    ).read_text()
    assert "## Purpose" in spec and "## ADDED Requirements" in spec
    assert "### Requirement: Quantity limit" in spec
    assert "#### Scenario: Quantity over limit" in spec
    assert "- **WHEN**" in spec and "- **THEN**" in spec


def test_baseline_render(tmp_path):
    ws = make_ws(tmp_path)
    path = render_baseline(ws, "order", "place-order", PURPOSE, [ST])
    text = path.read_text()
    assert "## Requirements" in text and "ADDED" not in text


def test_traceability_records_line_hashes(tmp_path):
    doc = {"packages": [], "statements": [ST]}
    rec = build_trace(make_ws(tmp_path), "order", "place-order", doc, FIXTURE)
    ev = rec["requirements"][0]["evidence"][0]
    assert ev["range_sha256"] and ev["file_sha256"]
    assert ev["analysis_ref"]["kind"] == "cfg"
    assert rec["requirements"][0]["gaps"] == ST["gaps"]


def test_render_via_store_and_cli(tmp_path):
    ws = make_ws(tmp_path)
    ledger = Ledger()
    from copy import deepcopy

    upsert_statement(ws, ledger, deepcopy(ST) | {"id": "TBD"}, "k1", purpose=PURPOSE)
    from typer.testing import CliRunner

    from derive_spec.cli import app

    result = CliRunner().invoke(
        app, ["render", "--mode", "change", "--source-root", str(FIXTURE), "--root", str(tmp_path), "--json"]
    )
    assert result.exit_code == 0, result.output
    out = json.loads(result.stdout)
    assert out["ok"]
    spec = tmp_path / "openspec/changes/derive-order-place-order/specs/order/place-order/spec.md"
    assert spec.exists()
    trace = tmp_path / "traceability/order/place-order.json"
    assert json.loads(trace.read_text())["requirements"][0]["id"] == "ORD-001"


@pytest.mark.openspec
def test_change_passes_openspec_strict(tmp_path):
    render_change(tmp_path, "order", "place-order", PURPOSE, [ST], [])
    import subprocess

    from derive_spec.render.gate import run

    subprocess.run(
        ["openspec", "init", "--tools", "none", "--no-animation"],
        cwd=tmp_path,
        capture_output=True,
        check=False,
    )
    ok, report = run(tmp_path, "changes")
    assert ok, json.dumps(report, indent=2)[:2000]


@pytest.mark.openspec
def test_gate_never_passes_vacuously(tmp_path):
    import subprocess

    from derive_spec.render.gate import run

    subprocess.run(
        ["openspec", "init", "--tools", "none", "--no-animation"], cwd=tmp_path, capture_output=True
    )
    ok, report = run(tmp_path, "change")  # nothing rendered yet
    assert not ok and report["summary"]["totals"]["items"] == 0 and report["errors"]


@pytest.mark.openspec
def test_cli_gate_validates_the_rendered_change_by_name(tmp_path):
    import subprocess
    from copy import deepcopy

    from typer.testing import CliRunner

    from derive_spec.cli import app

    ws = make_ws(tmp_path)
    upsert_statement(ws, Ledger(), deepcopy(ST) | {"id": "TBD"}, "k1", purpose=PURPOSE)
    subprocess.run(
        ["openspec", "init", "--tools", "none", "--no-animation"], cwd=tmp_path, capture_output=True
    )
    result = CliRunner().invoke(
        app, ["render", "--gate", "--json", "--source-root", str(FIXTURE), "--root", str(tmp_path)]
    )
    assert result.exit_code == 0, result.output
    out = json.loads(result.stdout)
    totals = out["gate"]["report"]["summary"]["totals"]
    assert out["ok"] and out["gate"]["ok"] and totals == {"items": 1, "passed": 1, "failed": 0}
    assert out["gate"]["report"]["items"][0]["id"] == "derive-order-place-order"
