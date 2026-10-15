"""Phase 9: hand-off to the target repo — plan packets, verdict labels, tasks.md, coverage report."""

import shutil
from pathlib import Path

from derive_spec.handoff import plan, record, report, tasks
from derive_spec.store import Ledger

from .conftest import QTY_EVIDENCE, build_bundle, submit_sub

TARGET = "shop-modulith"  # under tests/fixtures/
# Citable stand-in target code: sits at the fixture root so the assign-scoring scan of the fixture's
# src/main/java tree (which expects a structure-only fixture) never sees it.
TARGET_EVIDENCE_FILE = "PlaceOrderService.java"


def target_root() -> Path:
    return Path(__file__).parent / "fixtures" / TARGET


def land_three(fixture_ws, source):
    """Three verified statements in order/place-order (ids ORD-001..003)."""
    bundle = build_bundle(fixture_ws, source)
    base = {
        "kind": "validation",
        "requirement": 'The system SHALL reject an order with quantity above 100, with the message "too many".',
        "scenarios": [{"name": "Over limit", "when": "qty exceeds 100", "then": "rejected as too many"}],
        "evidence": [QTY_EVIDENCE],
    }
    statements = [
        {**base, "draft_key": "h-one", "title": "Quantity limit"},
        {
            **base,
            "draft_key": "h-two",
            "title": "Positive quantity",
            "requirement": "The system SHALL reject an order with a non-positive quantity.",
            "scenarios": [{"name": "Zero quantity", "when": "qty is zero or less", "then": "rejected"}],
        },
        {
            **base,
            "draft_key": "h-three",
            "title": "Persisted order",
            "requirement": "The system SHALL persist the placed order before returning it.",
            "scenarios": [{"name": "Saved row", "when": "an order passes validation", "then": "saved"}],
        },
    ]
    result = submit_sub(fixture_ws, source, bundle["bundle_id"], statements)
    assert [a["id"] for a in result["accepted"]] == ["ORD-001", "ORD-002", "ORD-003"]
    return result["accepted"]


def test_plan_shape(fixture_ws, fixture_source_copy):
    land_three(fixture_ws, fixture_source_copy)
    data = plan(fixture_ws)
    assert data["count"] == 3
    assert [s["id"] for s in data["statements"]] == ["ORD-001", "ORD-002", "ORD-003"]
    first = data["statements"][0]
    assert first["module"] == "order" and first["feature_package"] == "place-order"
    assert first["title"] == "Quantity limit"
    assert "SHALL" in first["requirement"]
    assert first["scenarios"] == [
        {"name": "Over limit", "when": "qty exceeds 100", "then": "rejected as too many"}
    ]
    assert first["evidence"] == [
        {
            "file": QTY_EVIDENCE["file"],
            "start_line": QTY_EVIDENCE["start_line"],
            "end_line": QTY_EVIDENCE["end_line"],
            "symbol": QTY_EVIDENCE["symbol"],
        }
    ]
    assert first["legacy_citations"] == [
        f"{QTY_EVIDENCE['file']}:{QTY_EVIDENCE['start_line']}-{QTY_EVIDENCE['end_line']} "
        f"[{QTY_EVIDENCE['symbol']}]"
    ]
    assert plan(fixture_ws, "billing", "issue-invoice")["count"] == 0
    assert plan(fixture_ws, "order", "place-order")["count"] == 3


def test_record_verdicts_and_findings(fixture_ws, fixture_source_copy):
    land_three(fixture_ws, fixture_source_copy)
    root = target_root()
    ok = record(
        fixture_ws,
        [
            {
                "id": "ORD-001",
                "verdict": "satisfied",
                "target_evidence": [
                    {
                        "file": TARGET_EVIDENCE_FILE,
                        "start_line": 1,
                        "end_line": 3,
                        "symbol": "PlaceOrderService",
                    }
                ],
                "note": "already there",
            },
            {"id": "ORD-002", "verdict": "added", "note": "nothing implements it"},
        ],
        root,
    )
    assert [r["id"] for r in ok["recorded"]] == ["ORD-001", "ORD-002"]
    assert ok["findings"] == []
    ledger = Ledger.load(fixture_ws)
    assert ledger.entries["ORD-001"]["handoff"]["verdict"] == "satisfied"
    assert ledger.entries["ORD-001"]["handoff"]["target_evidence"] == [
        {"file": TARGET_EVIDENCE_FILE, "start_line": 1, "end_line": 3, "symbol": "PlaceOrderService"}
    ]
    assert ledger.entries["ORD-002"]["handoff"]["target_evidence"] == []
    assert ledger.entries["ORD-002"]["handoff"]["note"] == "nothing implements it"
    assert ledger.entries["ORD-001"]["handoff"]["at"]


def test_record_unknown_id_missing_evidence_missing_file(fixture_ws, fixture_source_copy):
    land_three(fixture_ws, fixture_source_copy)
    result = record(
        fixture_ws,
        [
            {"id": "ORD-999", "verdict": "added"},
            {"id": "ORD-001", "verdict": "satisfied", "note": "no evidence given"},
            {
                "id": "ORD-002",
                "verdict": "modified",
                "target_evidence": [
                    {
                        "file": "src/main/java/no/such/File.java",
                        "start_line": 1,
                        "end_line": 2,
                        "symbol": "Nope",
                    }
                ],
            },
        ],
        target_root(),
    )
    assert result["recorded"] == []
    codes = [f["code"] for f in result["findings"]]
    assert "E_HANDOFF_UNKNOWN_ID" in codes
    assert "E_HANDOFF_EVIDENCE_REQUIRED" in codes
    assert "E_HANDOFF_EVIDENCE_FILE" in codes
    # nothing mutated
    ledger = Ledger.load(fixture_ws)
    assert all("handoff" not in e for e in ledger.entries.values())


def test_record_bad_verdict_and_relabel(fixture_ws, fixture_source_copy):
    land_three(fixture_ws, fixture_source_copy)
    result = record(
        fixture_ws,
        [
            {"id": "ORD-001", "verdict": "dropped"},
            {"id": "ORD-002", "verdict": "added"},
            {
                "id": "ORD-002",
                "verdict": "satisfied",
                "target_evidence": [
                    {
                        "file": TARGET_EVIDENCE_FILE,
                        "start_line": 1,
                        "end_line": 2,
                        "symbol": "PlaceOrderService",
                    }
                ],
            },
        ],
        target_root(),
    )
    codes = [f["code"] for f in result["findings"]]
    assert "E_HANDOFF_VERDICT" in codes
    assert "W_HANDOFF_DUP_LABEL" in codes
    assert [r["id"] for r in result["recorded"]] == ["ORD-002", "ORD-002"]  # re-label overwrites
    assert Ledger.load(fixture_ws).entries["ORD-002"]["handoff"]["verdict"] == "satisfied"


def test_tasks_per_scenario_and_satisfied_section(fixture_ws, fixture_source_copy):
    land_three(fixture_ws, fixture_source_copy)
    record(
        fixture_ws,
        [
            {
                "id": "ORD-001",
                "verdict": "satisfied",
                "target_evidence": [
                    {
                        "file": TARGET_EVIDENCE_FILE,
                        "start_line": 1,
                        "end_line": 3,
                        "symbol": "PlaceOrderService",
                    }
                ],
            },
            {"id": "ORD-002", "verdict": "added"},
            {
                "id": "ORD-003",
                "verdict": "modified",
                "target_evidence": [
                    {
                        "file": TARGET_EVIDENCE_FILE,
                        "start_line": 1,
                        "end_line": 5,
                        "symbol": "PlaceOrderService",
                    }
                ],
            },
        ],
        target_root(),
    )
    data = tasks(fixture_ws, "order", "place-order", target_root())
    assert data["path_suggestion"] == "openspec/changes/derive-order-place-order/tasks.md"
    content = data["content"]
    assert "- [ ] Implement Positive quantity: Zero quantity (ORD-002)" in content
    assert "  - WHEN qty is zero or less" in content
    assert "  - THEN rejected" in content
    assert "- [ ] Implement Persisted order: Saved row (ORD-003)" in content
    assert "<details><summary>Already satisfied (1)</summary>" in content
    assert f"- ORD-001 Quantity limit — satisfied: {TARGET_EVIDENCE_FILE}:1-3" in content
    assert "- [ ] Verify: `mvn clean test`" in content
    assert data["counts"] == {"statements": 3, "tasks": 2, "satisfied": 1, "skipped": 0}
    assert data["ids"] == {"tasked": ["ORD-002", "ORD-003"], "satisfied": ["ORD-001"], "skipped": []}


def test_tasks_skips_unlabeled(fixture_ws, fixture_source_copy):
    land_three(fixture_ws, fixture_source_copy)
    data = tasks(fixture_ws, "order", "place-order", target_root())
    assert data["ids"] == {"tasked": [], "satisfied": [], "skipped": ["ORD-001", "ORD-002", "ORD-003"]}
    assert data["counts"]["tasks"] == 0
    assert "Implement" not in data["content"]


def test_tasks_verify_command_from_conventions(tmp_path, fixture_ws, fixture_source_copy):
    land_three(fixture_ws, fixture_source_copy)
    root = tmp_path / "target"
    shutil.copytree(target_root(), root)
    (root / "AGENTS.md").write_text(
        "## Rules\n- Per task run `mvn -q clean verify test` before you finish.\n"
    )
    data = tasks(fixture_ws, "order", "place-order", root)
    assert "- [ ] Verify: `mvn -q clean verify test`" in data["content"]


def test_report_counts(fixture_ws, fixture_source_copy):
    land_three(fixture_ws, fixture_source_copy)
    data = report(fixture_ws)
    pkg = data["packages"][0]
    assert (pkg["module"], pkg["feature_package"]) == ("order", "place-order")
    assert pkg["statements"] == 3 and pkg["unlabeled"] == ["ORD-001", "ORD-002", "ORD-003"]
    record(
        fixture_ws,
        [
            {
                "id": "ORD-001",
                "verdict": "satisfied",
                "target_evidence": [
                    {
                        "file": TARGET_EVIDENCE_FILE,
                        "start_line": 1,
                        "end_line": 3,
                        "symbol": "PlaceOrderService",
                    }
                ],
            },
            {"id": "ORD-002", "verdict": "added"},
            {
                "id": "ORD-003",
                "verdict": "modified",
                "target_evidence": [
                    {
                        "file": TARGET_EVIDENCE_FILE,
                        "start_line": 1,
                        "end_line": 2,
                        "symbol": "PlaceOrderService",
                    }
                ],
            },
        ],
        target_root(),
    )
    result = record(fixture_ws, [], target_root())  # empty batch is fine
    assert result == {"recorded": [], "findings": []}
    data = report(fixture_ws)
    assert data["totals"]["verdicts"] == {"added": 1, "modified": 1, "satisfied": 1}
    assert data["totals"]["statements"] == 3 and data["totals"]["unlabeled"] == []
    assert report(fixture_ws, "billing")["packages"] == []
