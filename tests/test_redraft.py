"""Re-drafting support: revise:<id> replaces a statement in place, verifier warnings reach the drafter at
submit, and W_IMPL_DETAIL flags requirements written in legacy mechanics."""

from derive_spec.store import Ledger, load_doc
from derive_spec.verify import _verify_impl_detail

from .conftest import build_bundle, submit_sub
from .test_judge import fake_transport
from .test_phase4 import GOOD

REWORDED = {
    **GOOD,
    "draft_key": "revise:ORD-001",
    "title": "Order quantity ceiling",
    "requirement": 'The system SHALL refuse an order whose quantity is above 100, telling the user "too many".',
}


def _statement(**kw):
    return {
        "id": "ORD-009",
        "title": kw.get("title", "Some title"),
        "requirement": kw.get("requirement", "The system SHALL do the thing."),
        "scenarios": kw.get("scenarios", [{"name": "n", "when": "a customer acts", "then": "it happens"}]),
    }


def test_revise_replaces_in_place_and_keeps_the_id(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [REWORDED])
    assert not result["rejected"], result["rejected"]
    assert result["accepted"][0]["id"] == "ORD-001"
    doc = load_doc(fixture_ws, "order", "place-order")
    assert [(s["id"], s["title"]) for s in doc["statements"]] == [("ORD-001", "Order quantity ceiling")]
    ledger = Ledger.load(fixture_ws)
    assert ledger.next_seq == {"ORD": 1}  # no id burned for the revision
    assert ledger.entries["ORD-001"]["history"][-1]["by"] == "revise"


def test_revise_clears_stale_judgement(fixture_ws, fixture_source_copy):
    from derive_spec.judge import judge_statement

    bundle = build_bundle(fixture_ws, fixture_source_copy)
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    judge_statement(fixture_ws, fixture_source_copy, "ORD-001", transport=fake_transport())
    assert Ledger.load(fixture_ws).entries["ORD-001"]["status"] == "judged"
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [REWORDED])
    entry = Ledger.load(fixture_ws).entries["ORD-001"]
    assert entry["status"] == "verified" and "judge" not in entry and "quality" not in entry
    assert entry["history"][-1]["cleared"] == ["judge", "quality", "judge_priority"]


def test_revise_can_repeat_and_rejects_unknown_targets(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [REWORDED])
    again = {**REWORDED, "title": "Order quantity ceiling, reworded"}
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [again])
    assert result["accepted"][0]["id"] == "ORD-001" and "note" not in result["accepted"][0]
    titles = [s["title"] for s in load_doc(fixture_ws, "order", "place-order")["statements"]]
    assert titles == ["Order quantity ceiling, reworded"]
    fresh = build_bundle(fixture_ws, fixture_source_copy)  # this bundle's retry budget is spent
    missing = submit_sub(
        fixture_ws, fixture_source_copy, fresh["bundle_id"], [{**REWORDED, "draft_key": "revise:ORD-404"}]
    )
    codes = {f["code"] for r in missing["rejected"] for f in r["findings"]}
    assert codes == {"E_REVISE_TARGET"}


def test_verifier_warnings_reach_the_drafter(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    mechanical = {
        **GOOD,
        "draft_key": "k-mech",
        "requirement": (
            'POST /placeOrder.do via OrderServiceImpl#placeOrder SHALL reject quantities above 100 with "too many".'
        ),
    }
    from derive_spec.archmap import load as load_map
    from derive_spec.config import load as load_config
    from derive_spec.index import Index
    from derive_spec.submit import submit

    result = submit(
        fixture_ws,
        Index.load(fixture_ws.index_dir / "index.json"),
        fixture_source_copy,
        load_map(fixture_ws.arch_map),
        {"bundle_id": bundle["bundle_id"], "statements": [mechanical]},
        load_config(fixture_ws.root),
        dry_run=True,
    )
    assert not result["rejected"]  # a warning never blocks
    codes = [w["code"] for w in result["accepted"][0]["warnings"]]
    assert codes == ["W_IMPL_DETAIL", "W_PRIORITY_MISSING"]
    message = result["accepted"][0]["warnings"][0]["message"]
    assert "/placeOrder.do" in message and "OrderServiceImpl#placeOrder" in message


def test_impl_detail_patterns_and_clean_domain_text():
    flagged = {
        "transaction": "The save SHALL run with propagation REQUIRES_NEW on the chemReviewTransactionManager.",
        "enum": "The system SHALL email the user using EmailTemplates.ASSGN_CRT.",
        "datatables": 'The system SHALL read the term from "search[value]" and echo recordsTotal.',
        "wrapper": "The system SHALL return a MessageBean built from an AssignmentViewDTO.",
    }
    for name, requirement in flagged.items():
        assert _verify_impl_detail(_statement(requirement=requirement)), name
    clean = (
        "The system SHALL reject a new PM assignment when the case already has one with the same assessor "
        'code, telling the user "PM Assignment already exists!".'
    )
    assert _verify_impl_detail(_statement(requirement=clean)) == []
    in_scenario = _statement(
        scenarios=[{"name": "n", "when": "a POST to /updateAssignment.do", "then": "ok"}]
    )
    assert _verify_impl_detail(in_scenario)


def test_bundle_digest_carries_the_requirement_text(fixture_ws, fixture_source_copy):
    from derive_spec.context import render_text

    bundle = build_bundle(fixture_ws, fixture_source_copy)
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    rebuilt = build_bundle(fixture_ws, fixture_source_copy)
    [existing] = rebuilt["existing_statements"]
    assert existing["id"] == "ORD-001" and existing["requirement"] == GOOD["requirement"]
    assert f"    {GOOD['requirement']}" in render_text(rebuilt)  # a reviser sees what it is rewriting


def test_digest_lists_judged_statements_too(fixture_ws, fixture_source_copy):
    """A judged statement must stay visible to revisers (the pilot's digest hid every judged one)."""
    from derive_spec.judge import judge_statement

    bundle = build_bundle(fixture_ws, fixture_source_copy)
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    judge_statement(fixture_ws, fixture_source_copy, "ORD-001", transport=fake_transport())
    assert Ledger.load(fixture_ws).entries["ORD-001"]["status"] == "judged"
    assert [s["id"] for s in build_bundle(fixture_ws, fixture_source_copy)["existing_statements"]] == [
        "ORD-001"
    ]


def test_decision_coverage_warnings(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    rebuilt = build_bundle(fixture_ws, fixture_source_copy)  # now lists ORD-001
    silent = submit_sub(fixture_ws, fixture_source_copy, rebuilt["bundle_id"], [], decisions=[])
    assert {f["code"] for f in silent.get("findings", [])} == {"W_DECISION_MISSING"}
    stray = submit_sub(
        fixture_ws,
        fixture_source_copy,
        rebuilt["bundle_id"],
        [],
        decisions=[{"id": "ORD-001", "action": "keep"}, {"id": "ORD-777", "action": "keep"}],
    )
    assert {f["code"] for f in stray.get("findings", [])} == {"W_DECISION_UNKNOWN"}
    revised = submit_sub(fixture_ws, fixture_source_copy, rebuilt["bundle_id"], [REWORDED])
    assert "W_DECISION_MISSING" not in {f["code"] for f in revised.get("findings", [])}  # a revise decides


def test_overlap_ignores_shared_message_templates(fixture_ws, fixture_source_copy):
    from derive_spec.submit import _overlap_findings

    bundle = build_bundle(fixture_ws, fixture_source_copy)
    msg = {
        "file": "src/main/resources/shop.properties",
        "start_line": 2,
        "end_line": 2,
        "symbol": "prop:x",
        "anchors": ["x"],
    }
    first = {**GOOD, "evidence": [*GOOD["evidence"], msg]}
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [first])
    other = {"id": "ORD-050", "evidence": [msg]}
    found = _overlap_findings(
        fixture_ws, Ledger.load(fixture_ws), {"bundle_id": "other"}, ("order", "place-order"), other
    )
    assert found == []


def test_judge_dry_run_statement_never_calls_the_model(fixture_ws, fixture_source_copy, monkeypatch):
    import json

    from typer.testing import CliRunner

    from derive_spec import judge as judge_mod
    from derive_spec.cli import app

    bundle = build_bundle(fixture_ws, fixture_source_copy)
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])

    def boom(url, payload):
        raise AssertionError("dry run contacted the judge")

    monkeypatch.setattr(judge_mod, "default_transport", boom)
    res = CliRunner().invoke(
        app,
        [
            "judge",
            "--dry-run",
            "--statement",
            "ORD-001",
            "--json",
            "--root",
            str(fixture_ws.root),
            "--source-root",
            str(fixture_source_copy),
        ],
    )
    assert res.exit_code == 0, res.output
    out = json.loads(res.stdout)
    assert [c["id"] for c in out["candidates"]] == ["ORD-001"] and out["quality_pending"] == ["ORD-001"]


def test_revision_keeps_the_prior_version_and_its_gaps(fixture_ws, fixture_source_copy):
    from derive_spec.context import render_text
    from derive_spec.proposal import live_statements

    bundle = build_bundle(fixture_ws, fixture_source_copy)
    with_gap = {**GOOD, "gaps": ["Is the limit the same for wholesale customers?"]}
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [with_gap])
    rebuilt = build_bundle(fixture_ws, fixture_source_copy)
    assert "    gap: Is the limit the same for wholesale customers?" in render_text(rebuilt)
    submit_sub(fixture_ws, fixture_source_copy, rebuilt["bundle_id"], [REWORDED])  # gap not carried
    entry = Ledger.load(fixture_ws).entries["ORD-001"]
    assert entry["versions"][-1]["gaps"] == ["Is the limit the same for wholesale customers?"]
    assert entry["versions"][-1]["requirement"] == GOOD["requirement"]
    [live] = live_statements(fixture_ws, "order", "place-order")
    assert live["prior_gaps"] == ["Is the limit the same for wholesale customers?"]


def test_lint_flags_parameter_names_and_message_keys():
    assert _verify_impl_detail(
        _statement(requirement="The system SHALL ignore the branchChiefUsername value.")
    )
    assert _verify_impl_detail(_statement(requirement='The system SHALL show the "update.success" text.'))
    assert _verify_impl_detail(_statement(requirement="The system SHALL log ASSIGNMENT_COMPLETED events."))
    assert (
        _verify_impl_detail(_statement(requirement="The system SHALL let the branch chief be copied.")) == []
    )


def test_lint_flags_transport_detail():
    assert _verify_impl_detail(_statement(requirement="The system SHALL return the listing as JSON."))
    assert _verify_impl_detail(_statement(requirement="The check SHALL be an HTTP POST endpoint."))


def test_lint_flags_technical_titles_and_null_talk():
    assert _verify_impl_detail(_statement(title="updateAssignmentDueDate"))
    assert _verify_impl_detail(
        _statement(requirement="The system SHALL return a null value when the lookup finds nothing.")
    )
    assert (
        _verify_impl_detail(
            _statement(
                title="When the file is missing", requirement="The system SHALL leave the field empty."
            )
        )
        == []
    )
