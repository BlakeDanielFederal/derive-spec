"""Proposal packages: plan verification, full-package rendering, and the rubric check."""

import json
import subprocess
from copy import deepcopy

import pytest
from typer.testing import CliRunner

from derive_spec.cli import app
from derive_spec.proposal import check, facts, load_plan, submit_plan
from derive_spec.store import Ledger

from .conftest import FIXTURE, build_bundle, submit_sub
from .test_phase4 import GOOD

SECOND = {
    **GOOD,
    "draft_key": "k-pos",
    "title": "Quantity must be positive",
    "requirement": 'The system SHALL reject an order whose quantity is not positive with "quantity must be positive".',
    "scenarios": [
        {
            "name": "Zero quantity",
            "when": "a customer orders zero items",
            "then": 'rejected with "quantity must be positive"',
        }
    ],
    "evidence": [
        {
            "file": "src/main/java/com/acme/shop/service/impl/OrderServiceImpl.java",
            "start_line": 61,
            "end_line": 62,
            "symbol": "OrderServiceImpl#placeOrder",
            "anchors": ["if (qty <= 0)"],
        }
    ],
    "gaps": ["Should a negative quantity be reported differently from zero?"],
}

PLAN = {
    "module": "order",
    "feature_package": "place-order",
    "title": "Order quantity limits",
    "why": (
        "Customers can place orders the warehouse cannot fulfil. The new ordering service must refuse "
        "impossible quantities with a clear message before payment is taken."
    ),
    "themes": [
        {
            "name": "Quantity limits",
            "summary": "Orders outside the allowed quantity range are refused with a message the customer understands.",
            "statement_ids": ["ORD-001", "ORD-002"],
        }
    ],
    "out_of_scope": [
        {"item": "Bulk-order approvals", "reason": "Handled by the sales team outside the system"}
    ],
    "decisions": [
        {
            "question": "Should a negative quantity get its own message?",
            "why_it_matters": "Customers see the same message for zero and negative quantities today.",
            "options": ["Keep one message", "Separate messages"],
            "recommendation": "Keep one message",
            "statement_ids": ["ORD-002"],
        }
    ],
    "impact": {
        "users": ["Customers placing orders"],
        "data": ["Orders"],
        "integrations": [],
        "report_domains": [],
    },
    "design": {
        "context": "The ordering module already accepts orders; the quantity checks are new in the rewrite.",
        "goals": ["Refuse out-of-range quantities before payment"],
        "non_goals": [],
        "decisions": [
            {
                "decision": "Validate quantity in the service layer",
                "rationale": "All entry points share the service, so one check covers them.",
                "alternatives": ["Validate in each controller"],
            }
        ],
        "risks": [
            {"risk": "Clients relying on large orders", "mitigation": "Announce the limit before release"}
        ],
        "migration": ["Ship behind the existing order endpoint; no data migration"],
        "payload_shapes": ["Errors use the CommonApiErrorResponse envelope"],
        "schema_changes": "none",
    },
}


@pytest.fixture()
def package(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD, SECOND])
    assert [a["id"] for a in result["accepted"]] == ["ORD-001", "ORD-002"], result
    return fixture_ws, fixture_source_copy


def codes(result):
    return {f["code"] for f in result["findings"]}


def test_plan_must_cover_every_statement_exactly_once(package):
    ws, _ = package
    missing = deepcopy(PLAN)
    missing["themes"][0]["statement_ids"] = ["ORD-001"]
    assert "E_PLAN_COVERAGE" in codes(submit_plan(ws, missing, dry_run=True))
    twice = deepcopy(PLAN)
    twice["themes"].append({**twice["themes"][0], "name": "Again", "statement_ids": ["ORD-001"]})
    assert "E_PLAN_COVERAGE" in codes(submit_plan(ws, twice, dry_run=True))
    unknown = deepcopy(PLAN)
    unknown["themes"][0]["statement_ids"].append("ORD-404")
    assert "E_PLAN_UNKNOWN_ID" in codes(submit_plan(ws, unknown, dry_run=True))


def test_plan_must_address_every_gap_and_stay_product_facing(package):
    ws, _ = package
    no_gap = deepcopy(PLAN)
    no_gap["decisions"] = []
    assert "E_PLAN_GAPS" in codes(submit_plan(ws, no_gap, dry_run=True))
    jargon = deepcopy(PLAN)
    jargon["themes"][0]["summary"] = (
        "POST /placeOrder.do rejects orders via OrderServiceImpl#placeOrder checks."
    )
    assert "E_PLAN_JARGON" in codes(submit_plan(ws, jargon, dry_run=True))
    tooly = deepcopy(PLAN)
    tooly["why"] = (
        "These statements were extracted from the legacy code and verified; they need to be ported now."
    )
    assert "E_PLAN_TOOL_TALK" in codes(submit_plan(ws, tooly, dry_run=True))


def test_dry_run_stores_nothing_and_real_submit_stores(package):
    ws, _ = package
    assert submit_plan(ws, PLAN, dry_run=True)["ok"] and load_plan(ws, "order", "place-order") is None
    assert submit_plan(ws, PLAN)["stored"] and load_plan(ws, "order", "place-order") == PLAN


def test_facts_carry_gaps_tables_and_entry_points(package, fixture_index):
    ws, _ = package
    fct = facts(ws, fixture_index, "order", "place-order", None)
    by_id = {s["id"]: s for s in fct["statements"]}
    assert by_id["ORD-002"]["gaps"] and fct["gap_count"] == 1
    assert "ORDERS" in by_id["ORD-001"]["tables"]  # placeOrder saves through OrderRepository
    assert [e["id"] for e in fct["legacy_entry_points"]] == ["http:OrderController#placeOrder"]


def render(ws, src):
    return CliRunner().invoke(app, ["render", "--json", "--source-root", str(src), "--root", str(ws.root)])


def test_render_writes_the_full_package_and_check_passes(package):
    ws, src = package
    assert check(ws, ws.root, "order", "place-order", "derive-order-place-order")[0].code == "P_NO_PLAN"
    submit_plan(ws, PLAN)
    assert render(ws, src).exit_code == 0
    base = ws.root / "openspec/changes/derive-order-place-order"
    proposal = (base / "proposal.md").read_text()
    for section in ("## Why", "## What Changes", "## Capabilities", "## Out of Scope", "## Decisions Needed"):
        assert section in proposal
    assert "**Quantity limits**" in proposal and "Keep one message" in proposal
    design = (base / "design.md").read_text()
    assert "Alternatives considered" in design and "tsca-db" in design
    tasks = (base / "tasks.md").read_text()
    assert "## 1. Ratify the open product decisions" in tasks and "## 2. Quantity limits" in tasks
    assert tasks.count("Get a product-owner answer") == 0 and "- [ ] 1.1 " in tasks
    assert "- [ ] 2.3 Run `mvn clean test`" in tasks
    found = check(ws, ws.root, "order", "place-order", "derive-order-place-order")
    assert [f for f in found if f.level == "ERROR"] == [], [f.render() for f in found]


def test_rejected_statements_do_not_render(package):
    from derive_spec.review import set_review

    ws, src = package
    set_review(ws, Ledger.load(ws), "ORD-002", "rejected", by="pm")
    render(ws, src)
    spec = (ws.root / "openspec/changes/derive-order-place-order/specs/order/place-order/spec.md").read_text()
    assert "Quantity must be positive" not in spec


def test_check_fails_on_mechanics_and_unaddressed_quirks(package):
    ws, src = package
    submit_plan(ws, PLAN)
    render(ws, src)
    ledger = Ledger.load(ws)
    ledger.entries["ORD-001"]["quality"] = {"label": "legacy_quirk"}
    ledger.save(ws)
    found = {f.code for f in check(ws, ws.root, "order", "place-order", "derive-order-place-order")}
    assert "P_SPEC_QUIRK" in found


@pytest.mark.openspec
def test_rendered_package_passes_openspec_strict(package):
    ws, src = package
    subprocess.run(
        ["openspec", "init", "--tools", "none", "--no-animation"], cwd=ws.root, capture_output=True
    )
    submit_plan(ws, PLAN)
    result = CliRunner().invoke(
        app, ["render", "--gate", "--json", "--source-root", str(src), "--root", str(ws.root)]
    )
    out = json.loads(result.stdout)
    assert out["gate"]["ok"], json.dumps(out["gate"], indent=1)[:2000]
    status = subprocess.run(
        ["openspec", "status", "--change", "derive-order-place-order"],
        cwd=ws.root,
        capture_output=True,
        text=True,
    )
    assert "4/4 artifacts complete" in status.stdout, status.stdout
    assert FIXTURE.exists()


def test_prior_gaps_must_be_addressed_by_the_plan(package):
    ws, _ = package
    ledger = Ledger.load(ws)
    ledger.entries["ORD-001"]["versions"] = [{"gaps": ["Does the limit apply to returns?"]}]
    ledger.save(ws)
    result = submit_plan(ws, PLAN, dry_run=True)  # PLAN's only decision references ORD-002
    assert [f["element"] for f in result["findings"] if f["code"] == "E_PLAN_GAPS"] == ["ORD-001"]


def test_glossary_renders_as_terms(package):
    ws, src = package
    plan = {**PLAN, "glossary": [{"term": "Order", "meaning": "A customer's request to buy products"}]}
    assert submit_plan(ws, plan)["stored"]
    render(ws, src)
    proposal = (ws.root / "openspec/changes/derive-order-place-order/proposal.md").read_text()
    assert "## Terms" in proposal and "- **Order** — A customer's request to buy products" in proposal
    assert proposal.index("## Terms") < proposal.index("## What Changes")


def test_setup_tasks_render_as_the_first_build_group(package):
    ws, src = package
    plan = deepcopy(PLAN)
    plan["setup_tasks"] = [
        {
            "task": "Wire the shared order-permission check into the module",
            "verify": "the wiring unit test passes",
        }
    ]
    assert submit_plan(ws, plan)["stored"]
    assert render(ws, src).exit_code == 0
    tasks = (ws.root / "openspec/changes/derive-order-place-order/tasks.md").read_text()
    decisions = tasks.index("## 1. Ratify the open product decisions")
    setup = tasks.index("## 2. Setup and conventions")
    theme = tasks.index("## 3. Quantity limits")
    assert decisions < setup < theme
    assert (
        "- [ ] 2.1 Wire the shared order-permission check into the module — verify: the wiring unit test passes"
        in tasks
    )
    found = check(ws, ws.root, "order", "place-order", "derive-order-place-order")
    assert [f for f in found if f.level == "ERROR"] == [], [f.render() for f in found]


def test_out_of_scope_may_cite_dropped_statements(package):
    from derive_spec.store import retire_statement

    ws, _ = package
    assert retire_statement(ws, Ledger.load(ws), "ORD-002", "dead in the legacy code")
    plan = deepcopy(PLAN)
    plan["themes"][0]["statement_ids"] = ["ORD-001"]  # ORD-002 is no longer live
    plan["decisions"] = []  # the gap left with the retired statement
    plan["out_of_scope"].append(
        {
            "item": "Positive-quantity message",
            "reason": "The legacy check never fires; deliberately not carried over",
            "statement_ids": ["ORD-002"],
        }
    )
    result = submit_plan(ws, plan, dry_run=True)
    assert result["ok"], result["findings"]
    bad = deepcopy(plan)
    bad["decisions"] = [deepcopy(PLAN["decisions"][0])]  # decisions must not cite a dropped id
    assert "E_PLAN_UNKNOWN_ID" in codes(submit_plan(ws, bad, dry_run=True))


def test_impact_renders_as_sub_bullets_and_compact_proposals_stay_warn_free(package):
    ws, src = package
    submit_plan(ws, PLAN)
    render(ws, src)
    proposal = (ws.root / "openspec/changes/derive-order-place-order/proposal.md").read_text()
    assert "- **Users and roles**\n  - Customers placing orders" in proposal
    assert "- **Integrations**\n  - None." in proposal
    found = check(ws, ws.root, "order", "place-order", "derive-order-place-order")
    assert [f for f in found if f.level == "ERROR"] == [], [f.render() for f in found]
    assert not any(f.code == "P_PROPOSAL_LONG" for f in found)


def test_product_decisions_move_to_design_with_their_affected_requirements(package):
    ws, src = package
    submit_plan(ws, PLAN)
    render(ws, src)
    proposal = (ws.root / "openspec/changes/derive-order-place-order/proposal.md").read_text()
    assert "Affects:" not in proposal
    design = (ws.root / "openspec/changes/derive-order-place-order/design.md").read_text()
    section = design.index("## Product Decisions and the Requirements They Affect")
    assert section < design.index("## Risks / Trade-offs")
    assert "Affects: “Quantity must be positive”" in design


def test_decision_gated_requirements_carry_a_pending_note_in_the_spec(package):
    ws, src = package
    submit_plan(ws, PLAN)  # decision 1 gates ORD-002
    render(ws, src)
    spec = (ws.root / "openspec/changes/derive-order-place-order/specs/order/place-order/spec.md").read_text()
    block = spec.split("### Requirement: Quantity must be positive", 1)[1]
    assert "Pending decision 1: “Should a negative quantity get its own message?”" in block
    assert "records the verified legacy behavior" in block
    assert (
        "Pending decision"
        not in spec.split("### Requirement: Quantity limit", 1)[1].split("### Requirement:")[0]
    )


def test_facts_report_module_sibling_packages(tmp_path):
    from derive_spec.proposal import _target_layout

    pkg = tmp_path / "src/main/java/gov/epa/tsca/casemanagement/assignment"
    pkg.mkdir(parents=True)
    (pkg / "service").mkdir()
    (pkg / "service/AssignmentService.java").write_text("class AssignmentService {}")
    gateways = tmp_path / "src/main/java/gov/epa/tsca/casemanagement/gateways"
    gateways.mkdir()
    (gateways / "AssignmentController.java").write_text("class AssignmentController {}")
    layout = _target_layout(tmp_path, "casemanagement", "assignment")
    assert layout["module_packages"] == {"gateways": ["AssignmentController"]}
    assert layout["files"] == {"service": ["AssignmentService"]}


def test_spec_affecting_deferred_questions_mark_the_requirement(package):
    ws, src = package
    plan = deepcopy(PLAN)
    del plan["decisions"]  # isolate the deferred-question marker
    plan["decisions"] = [deepcopy(PLAN["decisions"][0])]
    plan["deferred_questions"] = [
        {
            "question": "Should an unknown sort column fail instead of answering unsorted?",
            "statement_ids": ["ORD-001"],
            "spec_affecting": True,
        }
    ]
    assert submit_plan(ws, plan)["stored"]
    render(ws, src)
    spec = (ws.root / "openspec/changes/derive-order-place-order/specs/order/place-order/spec.md").read_text()
    block = spec.split("### Requirement: Quantity limit", 1)[1].split("### Requirement:")[0]
    assert "> Open question: “Should an unknown sort column fail instead of answering unsorted?”" in block
    assert "design.md, Open Questions" in block


def test_test_kind_follows_what_the_scenarios_assert():
    from derive_spec.proposal import _test_kind

    gate = {"kind": "authorization", "scenarios": [{"when": "signed in", "then": "the page loads"}]}
    assert _test_kind(gate) == "@WebMvcTest slice (with method security enabled)"
    persisting_gate = {
        "kind": "authorization",
        "scenarios": [{"when": "permitted", "then": "the assignment is deleted"}],
    }
    assert _test_kind(persisting_gate) == "H2 @SpringBootTest"
    assert (
        _test_kind({"kind": "validation", "scenarios": [{"when": "x", "then": "nothing is saved"}]})
        == "H2 @SpringBootTest"
    )


def test_frontend_themes_render_as_hand_overs(package):
    ws, src = package
    plan = deepcopy(PLAN)
    plan["themes"] = [
        {**PLAN["themes"][0], "statement_ids": ["ORD-001"]},
        {
            "name": "Order screen behavior",
            "summary": "The order screen shows the quantity message beside the field the customer typed in.",
            "statement_ids": ["ORD-002"],
            "layer": "frontend",
        },
    ]
    assert submit_plan(ws, plan)["stored"]
    assert render(ws, src).exit_code == 0
    base = ws.root / "openspec/changes/derive-order-place-order"
    tasks = (base / "tasks.md").read_text()
    front = tasks.split("## 3. Order screen behavior (front end)", 1)[1]
    assert "Hand “Quantity must be positive” to the front-end team and verify" in front
    assert "mvn clean test" not in front and "Implement" not in front
    assert "built in the new screens" in (base / "proposal.md").read_text()
    spec = (base / "specs/order/place-order/spec.md").read_text()
    block = spec.split("### Requirement: Quantity must be positive", 1)[1]
    assert "> Screen behavior: the new front end implements this requirement" in block
    found = check(ws, ws.root, "order", "place-order", "derive-order-place-order")
    assert [f for f in found if f.level == "ERROR"] == [], [f.render() for f in found]


def test_planned_fixes_cover_gaps_and_gate_tasks(package):
    ws, src = package
    plan = deepcopy(PLAN)
    plan["decisions"] = []
    plan["planned_fixes"] = [
        {
            "fix": "Tell the customer a negative quantity is not allowed.",
            "today": "A negative quantity gets the same message as zero.",
            "statement_ids": ["ORD-002"],
        }
    ]
    result = submit_plan(ws, plan)
    assert result["stored"], result["findings"]  # the fix addresses ORD-002's gap: no E_PLAN_GAPS
    ledger = Ledger.load(ws)
    ledger.entries["ORD-002"]["quality"] = {"label": "legacy_quirk"}
    ledger.save(ws)
    assert render(ws, src).exit_code == 0
    base = ws.root / "openspec/changes/derive-order-place-order"
    proposal = (base / "proposal.md").read_text()
    assert "## Fixes We Will Make Unless You Object" in proposal
    assert "- **F1. Tell the customer a negative quantity is not allowed.** Today: A negative" in proposal
    tasks = (base / "tasks.md").read_text()
    assert "the 1 planned fixes" in tasks and "— as settled by planned fix F1" in tasks
    spec = (base / "specs/order/place-order/spec.md").read_text()
    assert "> Planned fix F1: “Tell the customer a negative quantity is not allowed.”" in spec
    found = {f.code for f in check(ws, ws.root, "order", "place-order", "derive-order-place-order")}
    assert "P_SPEC_QUIRK" not in found  # a planned fix addresses a probable legacy defect


def test_decisions_read_on_their_own(package):
    ws, src = package
    plan = deepcopy(PLAN)
    plan["decisions"][0].update(
        today="Zero and negative quantities get the same message.",
        decided_by="The ordering product owner",
        decide_by="before the 'Quantity limits' theme starts",
    )
    assert submit_plan(ws, plan)["stored"]
    render(ws, src)
    proposal = (ws.root / "openspec/changes/derive-order-place-order/proposal.md").read_text()
    block = proposal.split("## Decisions Needed", 1)[1]
    assert "   - Today: Zero and negative quantities get the same message." in block
    assert "   - Options:\n     - Keep one message\n     - Separate messages" in block
    assert "   - Decided by: The ordering product owner — before the 'Quantity limits' theme starts" in block
    tasks = (ws.root / "openspec/changes/derive-order-place-order/tasks.md").read_text()
    assert "“Quantity must be positive”" in tasks and "— as settled by decision 1" in tasks
    assert (
        "(1 requirements)" not in proposal
        and "requirements)" not in proposal.split("## What Changes")[1].split("##")[0]
    )


def test_delivery_grouped_fixes_and_decision_fallback(package):
    ws, src = package
    plan = deepcopy(PLAN)
    plan["decisions"][0].update(if_unanswered="The recommendation stands.")
    plan["delivery"] = ["This change ships first.", "The order screens follow in a separate change."]
    plan["fixes_reviewed_by"] = "The ordering product owner, at the ratification meeting."
    plan["planned_fixes"] = [
        {
            "fix": "Zero quantities get their own message.",
            "today": "They share one.",
            "statement_ids": ["ORD-002"],
            "area": "Messages",
        },
        {
            "fix": "Large orders are logged.",
            "today": "Nothing is logged.",
            "statement_ids": ["ORD-001"],
            "area": "Audit",
        },
        {
            "fix": "Negative quantities get their own message.",
            "today": "They share one.",
            "statement_ids": ["ORD-002"],
            "area": "Messages",
        },
    ]
    assert submit_plan(ws, plan)["stored"]
    render(ws, src)
    proposal = (ws.root / "openspec/changes/derive-order-place-order/proposal.md").read_text()
    assert proposal.index("## When Users Get It") < proposal.index("## Capabilities")
    assert "1. This change ships first." in proposal
    assert proposal.index("## Decisions Needed") < proposal.index("## Fixes We Will Make Unless You Object")
    assert "   - If not answered in time: The recommendation stands." in proposal
    fixes = proposal.split("## Fixes We Will Make Unless You Object", 1)[1]
    assert "Who may object: The ordering product owner, at the ratification meeting." in fixes
    messages = fixes.split("### Messages", 1)[1].split("###", 1)[0]
    assert "**F1. Zero quantities" in messages and "**F3. Negative quantities" in messages  # numbers kept
    assert "**F2. Large orders are logged.**" in fixes.split("### Audit", 1)[1]
    found = check(ws, ws.root, "order", "place-order", "derive-order-place-order")
    assert [f for f in found if f.level == "ERROR"] == [], [f.render() for f in found]


def test_what_changes_points_at_decisions_and_ratification_names_deciders(package):
    ws, src = package
    plan = deepcopy(PLAN)
    plan["decisions"][0]["decided_by"] = "The ordering product owner"
    plan["delivery"] = ["This change ships first."]
    plan["planned_fixes"] = [
        {
            "fix": "Large orders are logged.",
            "today": "Nothing is logged.",
            "statement_ids": ["ORD-001"],
            "area": "Audit",
        }
    ]
    plan["fix_area_reviewers"] = {"Audit": "The audit lead"}
    assert submit_plan(ws, plan)["stored"]
    render(ws, src)
    base = ws.root / "openspec/changes/derive-order-place-order"
    proposal = (base / "proposal.md").read_text()
    bullet = next(line for line in proposal.splitlines() if line.startswith("- **Quantity limits**"))
    assert bullet.endswith("*Decision 1 may change this.*")
    assert "### Audit\n\nWho may object: The audit lead" in proposal
    tasks = (base / "tasks.md").read_text()
    assert (
        "  - Decision 1 (Should a negative quantity get its own message?): The ordering product owner"
        in tasks
    )
    assert "  - Fixes, Audit: The audit lead" in tasks
    assert "set the date of each delivery step and each decision's deadline" in tasks
