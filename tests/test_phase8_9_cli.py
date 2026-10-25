"""CLI wiring for Phase 8 (judge, review, metrics) and Phase 9 (handoff)."""

import json

import pytest
from typer.testing import CliRunner

from derive_spec.cli import app

from .conftest import build_bundle, submit_sub
from .test_phase4 import GOOD


@pytest.fixture()
def ws_with_statement(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    return fixture_ws, fixture_source_copy


def test_judge_dry_run_lists_candidates(ws_with_statement):
    ws, _ = ws_with_statement
    result = CliRunner().invoke(app, ["judge", "--dry-run", "--json", "--root", str(ws.root)])
    assert result.exit_code == 0, result.output
    out = json.loads(result.stdout)
    assert out["dry_run"] and out["candidates"][0]["id"] == "ORD-001"


def test_judge_records_via_cli(ws_with_statement, monkeypatch):
    from derive_spec import judge as judge_mod

    def fake_transport(url, payload):
        if "priority" in payload["questions"]:
            return {"answers": {"priority": {"choice": "P1", "confidence": 0.7}}}
        if "quality" in payload["questions"]:
            return {"answers": {"quality": {"choice": "business_rule", "confidence": 0.8}}}
        return {
            "questions": {
                "verdict": {"choice": "supported", "confidence": 0.9},
                "support": {"noul": 0.97},
            }
        }

    monkeypatch.setattr(judge_mod, "default_transport", fake_transport)
    ws, src = ws_with_statement
    result = CliRunner().invoke(app, ["judge", "--json", "--root", str(ws.root), "--source-root", str(src)])
    assert result.exit_code == 0, result.output
    out = json.loads(result.stdout)
    assert out["results"][0]["judge"]["verdict"] == "supported"
    assert out["results"][0]["quality"]["label"] == "business_rule"


def test_review_and_metrics_cli(ws_with_statement):
    ws, _ = ws_with_statement
    out = json.loads(CliRunner().invoke(app, ["review", "list", "--json", "--root", str(ws.root)]).stdout)
    assert out["depth"] == 1 and out["queue"][0]["id"] == "ORD-001"
    result = CliRunner().invoke(
        app,
        [
            "review",
            "set",
            "ORD-001",
            "--status",
            "accepted",
            "--by",
            "blake",
            "--json",
            "--root",
            str(ws.root),
        ],
    )
    assert result.exit_code == 0, result.output
    out = json.loads(CliRunner().invoke(app, ["review", "list", "--json", "--root", str(ws.root)]).stdout)
    assert out["depth"] == 0
    result = CliRunner().invoke(app, ["metrics", "--json", "--root", str(ws.root)])
    assert result.exit_code == 0
    m = json.loads(result.stdout)
    assert m["store"]["statements"]["total"] == 1
    assert m["submissions"]["accepted"] == 1
    bad = CliRunner().invoke(
        app, ["review", "set", "ORD-404", "--status", "accepted", "--by", "x", "--root", str(ws.root)]
    )
    assert bad.exit_code == 2


def test_handoff_cli_round_trip(ws_with_statement, tmp_path):
    ws, _ = ws_with_statement
    target = tmp_path / "target"
    (target / "src/main/java/com/acme/order").mkdir(parents=True)
    impl = target / "src/main/java/com/acme/order/PlaceOrderService.java"
    impl.write_text("class PlaceOrderService { /* implements the quantity limit */ }\n")

    result = CliRunner().invoke(
        app, ["handoff", "plan", "--module", "order/place-order", "--root", str(ws.root)]
    )
    assert result.exit_code == 0, result.output
    plan = json.loads(result.stdout)
    assert plan["count"] == 1 and plan["statements"][0]["id"] == "ORD-001"

    labels = {
        "labels": [
            {
                "id": "ORD-001",
                "verdict": "satisfied",
                "target_evidence": [
                    {
                        "file": "src/main/java/com/acme/order/PlaceOrderService.java",
                        "start_line": 1,
                        "end_line": 1,
                        "symbol": "PlaceOrderService",
                    }
                ],
                "note": "already implemented",
            }
        ]
    }
    runner = CliRunner()
    result = runner.invoke(
        app,
        ["handoff", "record", "--stdin", "--target-root", str(target), "--json", "--root", str(ws.root)],
        input=json.dumps(labels),
    )
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["recorded"][0]["verdict"] == "satisfied"

    result = runner.invoke(app, ["handoff", "report", "--module", "order", "--root", str(ws.root)])
    rep = json.loads(result.stdout)
    assert rep["totals"]["verdicts"]["satisfied"] == 1 and rep["totals"]["unlabeled"] == []

    result = runner.invoke(
        app,
        [
            "handoff",
            "tasks",
            "--module",
            "order",
            "--fp",
            "place-order",
            "--target-root",
            str(target),
            "--root",
            str(ws.root),
        ],
    )
    tasks = json.loads(result.stdout)
    assert tasks["counts"]["satisfied"] == 1 and tasks["counts"]["tasks"] == 0
    assert "mvn clean test" in tasks["content"] and "Already satisfied" in tasks["content"]
