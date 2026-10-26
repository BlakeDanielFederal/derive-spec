"""Statement priority (P0/P1/P2) and rule cards: draft-only fields recorded on the ledger, grounded where they
state facts about the code, and carried to the review queue, metrics, facts, the sidecar and the proposal."""

import copy

import pytest

from derive_spec.store import Ledger, load_doc, priority_of, rule_card_of, upsert_statement, validate_doc
from derive_spec.workspace import Workspace

from .conftest import build_bundle, submit_sub
from .test_phase4 import GOOD

CARD = {
    "example": {
        "given": "an order for 150 units",
        "when": "it is placed",
        "then": 'it is refused with "too many"',
    },
    "parameters": [{"name": "Largest quantity accepted", "value": "100"}],
    "edge_cases": ['a quantity of exactly 100 is accepted, above it is refused with "too many"'],
    "suspected_defect": "A quantity of zero passes the check; a positive quantity is probably intended.",
}
CARDED_P0 = {
    **copy.deepcopy(GOOD),
    "priority": "P0",
    "priority_reason": "an oversized order is costly to reverse",
    **copy.deepcopy(CARD),
}


def _codes(item) -> list[str]:
    return [w["code"] for w in item.get("warnings", [])]


def _dry_run(ws, source, bundle_id, statements):
    from derive_spec.archmap import load as load_map
    from derive_spec.config import load as load_config
    from derive_spec.index import Index
    from derive_spec.submit import submit

    sub = {"bundle_id": bundle_id, "statements": statements}
    index = Index.load(ws.index_dir / "index.json")
    return submit(ws, index, source, load_map(ws.arch_map), sub, load_config(ws.root), dry_run=True)


# -- 1.2 submit strips the draft-only fields and warns on a missing priority ------------------------------


def test_carded_p0_draft_is_recorded_on_the_ledger_only(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [CARDED_P0])
    assert not result["rejected"], result["rejected"]
    accepted = result["accepted"][0]
    assert accepted["priority"] == "P0" and "W_PRIORITY_MISSING" not in _codes(accepted)
    doc = load_doc(fixture_ws, "order", "place-order")
    stored = doc["statements"][0]
    for field in ("priority", "priority_reason", *CARD):
        assert field not in stored, field
    assert validate_doc(doc) == []
    entry = Ledger.load(fixture_ws).entries[accepted["id"]]
    assert priority_of(entry) == {
        "value": "P0",
        "reason": "an oversized order is costly to reverse",
        "source": "drafted",
    }
    assert rule_card_of(entry) == CARD


def test_missing_priority_is_warned_on_dry_run_and_real_submit(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    dry = _dry_run(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    assert "W_PRIORITY_MISSING" in _codes(dry["accepted"][0]) and dry["accepted"][0]["priority"] == "unrated"
    real = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    assert "W_PRIORITY_MISSING" in _codes(real["accepted"][0])
    entry = Ledger.load(fixture_ws).entries[real["accepted"][0]["id"]]
    assert priority_of(entry)["value"] == "unrated" and rule_card_of(entry) == {}


def test_p0_without_reason_is_rejected(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    draft = {**copy.deepcopy(GOOD), "priority": "P0"}
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [draft])
    assert not result["accepted"]
    assert any("priority_reason" in f["message"] for f in result["findings"]), result


# -- 1.3 store: helpers, insert, revisions ----------------------------------------------------------------

PURPOSE = "A real purpose for this feature package, long enough to pass."
EV = {"file": "a.java", "start_line": 1, "end_line": 2, "symbol": "m", "anchors": ["x"]}


def _stmt(title="Rule one"):
    return {
        "id": "TBD",
        "module": "order",
        "feature_package": "place-order",
        "kind": "rule",
        "title": title,
        "requirement": "The system SHALL do the thing.",
        "scenarios": [{"name": "n", "when": "w", "then": "t"}],
        "evidence": [EV],
    }


def _ws(tmp_path) -> Workspace:
    ws = Workspace(tmp_path)
    ws.state.mkdir(parents=True)
    return ws


DRAFTED_P1 = {"value": "P1", "reason": "", "source": "drafted"}
CARD_A = {"edge_cases": ["one"], "suspected_defect": "looks wrong"}
CARD_B = {"edge_cases": ["two"]}


def test_helpers_read_an_entry_written_before_priority_existed():
    old = {"id": "ORD-001", "status": "judged", "history": []}
    assert priority_of(old) == {"value": "unrated", "reason": "", "source": None}
    assert rule_card_of(old) == {}


def test_a_persons_priority_wins_over_the_drafted_one():
    entry = {
        "priority": DRAFTED_P1,
        "review": {"status": "accepted", "priority": "P0", "note": "moves money"},
    }
    assert priority_of(entry) == {"value": "P0", "reason": "moves money", "source": "review"}


def test_insert_records_priority_and_card(tmp_path):
    ws = _ws(tmp_path)
    ledger = Ledger.load(ws)
    sid = upsert_statement(ws, ledger, _stmt(), "k1", purpose=PURPOSE, priority=DRAFTED_P1, rule_card=CARD_A)
    entry = Ledger.load(ws).entries[sid]
    assert entry["priority"] == DRAFTED_P1 and entry["rule_card"] == CARD_A
    assert "versions" not in entry


def test_revision_replaces_the_card_and_keeps_the_old_one(tmp_path):
    ws = _ws(tmp_path)
    ledger = Ledger.load(ws)
    sid = upsert_statement(ws, ledger, _stmt(), "k1", purpose=PURPOSE, priority=DRAFTED_P1, rule_card=CARD_A)
    upsert_statement(ws, ledger, _stmt("Rule one, revised"), "k1", purpose=PURPOSE, rule_card=CARD_B)
    entry = Ledger.load(ws).entries[sid]
    assert entry["rule_card"] == CARD_B
    assert "priority" not in entry  # the revising draft set none
    assert entry["versions"][-1]["rule_card"] == CARD_A
    assert entry["versions"][-1]["priority"] == DRAFTED_P1


def test_revision_without_card_removes_both(tmp_path):
    ws = _ws(tmp_path)
    ledger = Ledger.load(ws)
    sid = upsert_statement(ws, ledger, _stmt(), "k1", purpose=PURPOSE, priority=DRAFTED_P1, rule_card=CARD_A)
    upsert_statement(ws, ledger, _stmt("Rule one, revised"), "k1", purpose=PURPOSE)
    entry = Ledger.load(ws).entries[sid]
    assert "rule_card" not in entry and "priority" not in entry
    assert priority_of(entry)["value"] == "unrated"
    assert entry["versions"][-1]["rule_card"] == CARD_A


def test_revision_clears_a_persons_priority_and_names_it(tmp_path):
    ws = _ws(tmp_path)
    ledger = Ledger.load(ws)
    sid = upsert_statement(ws, ledger, _stmt(), "k1", purpose=PURPOSE, priority=DRAFTED_P1)
    ledger.entries[sid]["review"] = {
        "status": "accepted",
        "by": "ana",
        "priority": "P0",
        "note": "moves money",
    }
    upsert_statement(ws, ledger, _stmt("Rule one, revised"), "k1", purpose=PURPOSE, priority=DRAFTED_P1)
    entry = Ledger.load(ws).entries[sid]
    assert "review" not in entry and priority_of(entry) == DRAFTED_P1
    assert "review priority" in entry["history"][-1]["cleared"]


# -- 2.1 grounding the card ------------------------------------------------------------------------------


def _rejected_codes(result) -> list[str]:
    return [f["code"] for r in result["rejected"] for f in r["findings"]]


def test_invented_number_in_parameters_is_rejected(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    draft = {**copy.deepcopy(GOOD), "parameters": [{"name": "Largest quantity accepted", "value": "500"}]}
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [draft])
    assert not result["accepted"]
    messages = [
        f["message"] for r in result["rejected"] for f in r["findings"] if f["code"] == "E_LITERAL_UNGROUNDED"
    ]
    assert messages and all("rule card parameters" in m and "500" in m for m in messages)


def test_grounded_quoted_message_in_edge_cases_is_accepted(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    draft = {**copy.deepcopy(GOOD), "edge_cases": ['a quantity above 100 is refused with "too many"']}
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [draft])
    assert not result["rejected"], _rejected_codes(result)


def test_ungrounded_quote_in_suspected_defect_is_rejected(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    draft = {**copy.deepcopy(GOOD), "suspected_defect": 'The refusal says "quantity invalid" for every case.'}
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [draft])
    assert "E_LITERAL_UNGROUNDED" in _rejected_codes(result)


def test_invented_values_in_the_example_are_not_checked(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    example = {
        "given": 'customer "C-90210" orders 150 units',
        "when": "the order is placed",
        "then": "it is refused",
    }
    draft = {**copy.deepcopy(GOOD), "example": example}
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [draft])
    assert not result["rejected"], _rejected_codes(result)


# -- 2.2 comment-only evidence ---------------------------------------------------------------------------


def _comment_only(tmp_path, name: str, text: str, start: int, end: int) -> list[str]:
    from derive_spec.verify import _verify_comment_only

    (tmp_path / name).write_text(text, encoding="utf-8")
    st = {"id": "ORD-900", "evidence": [{"file": name, "start_line": start, "end_line": end}]}
    return [f.code for f in _verify_comment_only(st, tmp_path)]


JAVA = """package demo;

/**
 * Orders above 100 units get a discount.
 */
class Pricing {
    // the discount threshold
    int threshold = 100; // trailing comment
    /* starts here
       still inside
    */
}
"""


def test_javadoc_only_citation_is_warned(tmp_path):
    assert _comment_only(tmp_path, "Pricing.java", JAVA, 3, 5) == ["W_EVIDENCE_COMMENT_ONLY"]


def test_code_with_a_comment_is_not_warned(tmp_path):
    assert _comment_only(tmp_path, "Pricing.java", JAVA, 7, 8) == []  # a comment line plus code


def test_line_inside_a_multi_line_block_is_warned(tmp_path):
    assert _comment_only(tmp_path, "Pricing.java", JAVA, 10, 10) == ["W_EVIDENCE_COMMENT_ONLY"]


def test_properties_value_is_data_not_comment(tmp_path):
    props = "# discount settings\n! legacy note\nshop.discount.threshold=500\n"
    assert _comment_only(tmp_path, "shop.properties", props, 3, 3) == []
    assert _comment_only(tmp_path, "shop.properties", props, 1, 2) == ["W_EVIDENCE_COMMENT_ONLY"]


def test_html_and_sql_comments(tmp_path):
    html = '<div>\n  <!-- hidden for\n       archived cases -->\n  <span th:text="x"></span>\n</div>\n'
    assert _comment_only(tmp_path, "case.html", html, 2, 3) == ["W_EVIDENCE_COMMENT_ONLY"]
    assert _comment_only(tmp_path, "case.html", html, 3, 4) == []
    sql = "-- latest meeting per case\nSELECT MAX(meeting_date)\n  FROM agenda;\n"
    assert _comment_only(tmp_path, "vw.sql", sql, 1, 1) == ["W_EVIDENCE_COMMENT_ONLY"]
    assert _comment_only(tmp_path, "vw.sql", sql, 1, 2) == []


def test_unknown_file_type_is_never_warned(tmp_path):
    assert _comment_only(tmp_path, "notes.yaml", "# all comment\n# lines\n", 1, 2) == []


def test_comment_only_draft_is_accepted_with_the_warning(fixture_ws, fixture_source_copy, fixture_index):
    from derive_spec.verify import verify_document

    impl = fixture_source_copy / "src/main/java/com/acme/shop/service/impl/OrderServiceImpl.java"
    lines = impl.read_text(encoding="utf-8").splitlines()
    lines[64] = "            // refuse orders above the largest quantity"  # line 65, inside placeOrder
    impl.write_text("\n".join(lines) + "\n", encoding="utf-8")
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    draft = {
        **copy.deepcopy(GOOD),
        "requirement": "The system SHALL refuse an order above the largest quantity it accepts.",
        "scenarios": [
            {"name": "Oversized", "when": "a customer orders too much", "then": "the order is refused"}
        ],
        "evidence": [
            {
                "file": "src/main/java/com/acme/shop/service/impl/OrderServiceImpl.java",
                "start_line": 65,
                "end_line": 65,
                "symbol": "OrderServiceImpl#placeOrder",
                "anchors": ["refuse orders above the largest quantity"],
            }
        ],
    }
    dry = _dry_run(fixture_ws, fixture_source_copy, bundle["bundle_id"], [draft])
    assert not dry["rejected"], dry["rejected"]
    assert "W_EVIDENCE_COMMENT_ONLY" in _codes(dry["accepted"][0])
    st = {
        **{k: v for k, v in draft.items() if k != "draft_key"},
        "id": "ORD-900",
        "module": "order",
        "feature_package": "place-order",
    }
    doc = {
        "packages": [{"module": "order", "feature_package": "place-order", "purpose": PURPOSE}],
        "statements": [st],
    }
    codes = [f.code for f in verify_document(doc, index=fixture_index, source_root=fixture_source_copy)]
    assert "W_EVIDENCE_COMMENT_ONLY" in codes  # `derive-spec verify` runs the same core verifier


# -- 3.1 review set --priority ---------------------------------------------------------------------------


def _accept(ws, source, drafts):
    bundle = build_bundle(ws, source)
    result = submit_sub(ws, source, bundle["bundle_id"], drafts)
    assert not result["rejected"], result["rejected"]
    return [a["id"] for a in result["accepted"]]


def _review(ws, *args):
    from typer.testing import CliRunner

    from derive_spec.cli import app

    return CliRunner().invoke(app, ["review", *args, "--root", str(ws.root)])


def test_a_persons_priority_wins_and_a_bad_value_changes_nothing(fixture_ws, fixture_source_copy):
    (sid,) = _accept(fixture_ws, fixture_source_copy, [{**copy.deepcopy(GOOD), "priority": "P1"}])
    ok = _review(
        fixture_ws, "set", sid, "--status", "accepted", "--by", "ana", "--priority", "P0", "--note", "costly"
    )
    assert ok.exit_code == 0, ok.output
    entry = Ledger.load(fixture_ws).entries[sid]
    assert priority_of(entry) == {"value": "P0", "reason": "costly", "source": "review"}
    before = (fixture_ws.state / "ledger.json").read_bytes()
    bad = _review(fixture_ws, "set", sid, "--status", "accepted", "--by", "ana", "--priority", "high")
    assert bad.exit_code == 2 and "P0, P1, P2" in bad.output
    assert (fixture_ws.state / "ledger.json").read_bytes() == before
    again = _review(fixture_ws, "set", sid, "--status", "needs-edits", "--by", "bo", "--note", "split it")
    assert again.exit_code == 0
    kept = priority_of(Ledger.load(fixture_ws).entries[sid])
    assert kept == {"value": "P0", "reason": "costly", "source": "review"}  # kept, with its own reason


# -- 3.2 review queue ------------------------------------------------------------------------------------


def _queue(ws):
    from derive_spec.review import review_queue

    return review_queue(ws)


def test_queue_orders_by_priority_and_names_urgency(fixture_ws, fixture_source_copy):
    low = {**copy.deepcopy(GOOD), "draft_key": "k-low", "priority": "P2"}
    high = {
        **copy.deepcopy(GOOD),
        "draft_key": "k-high",
        "title": "Quantity limit, critical",
        "priority": "P0",
        "priority_reason": "costly to reverse",
    }
    ids = _accept(fixture_ws, fixture_source_copy, [low, high])
    queue = _queue(fixture_ws)
    assert [i["id"] for i in queue] == [ids[1], ids[0]]  # P0 first though its id is later
    assert [(i["priority"], i["urgency"]) for i in queue] == [("P0", "normal"), ("P2", "normal")]


def test_basis_tiebreak_holds_under_equal_priority(fixture_ws, fixture_source_copy):
    from .test_statement_basis import CHARGE, _make_charge_ambiguous

    bundle = build_bundle(fixture_ws, fixture_source_copy)
    _make_charge_ambiguous(fixture_ws, bundle["bundle_id"])
    drafts = [{**copy.deepcopy(GOOD), "priority": "P1"}, {**copy.deepcopy(CHARGE), "priority": "P1"}]
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], drafts)
    assert not result["rejected"], result["rejected"]
    direct_id, inferred_id = (a["id"] for a in result["accepted"])
    assert [i["id"] for i in _queue(fixture_ws)] == [inferred_id, direct_id]


def test_suspected_defect_goes_to_rank_zero(fixture_ws, fixture_source_copy):
    plain = {**copy.deepcopy(GOOD), "draft_key": "k-plain", "priority": "P0", "priority_reason": "costly"}
    flagged = {
        **copy.deepcopy(GOOD),
        "draft_key": "k-flagged",
        "title": "Quantity limit, flagged",
        "priority": "P2",
        "suspected_defect": "A quantity of zero passes the check; a positive quantity is probably intended.",
    }
    ids = _accept(fixture_ws, fixture_source_copy, [plain, flagged])
    queue = _queue(fixture_ws)
    assert queue[0]["id"] == ids[1]
    assert (queue[0]["rank"], queue[0]["urgency"], queue[0]["reason"]) == (0, "high", "suspected defect")


def test_review_list_text_shows_urgency_and_priority(fixture_ws, fixture_source_copy):
    (sid,) = _accept(fixture_ws, fixture_source_copy, [{**copy.deepcopy(GOOD), "priority": "P1"}])
    out = _review(fixture_ws, "list")
    assert out.exit_code == 0 and f"{sid}  [normal]  [P1]" in out.output


# -- 3.3 metrics -----------------------------------------------------------------------------------------


def test_metrics_count_priority_and_cards(fixture_ws, fixture_source_copy):
    from derive_spec.metrics import compute

    drafts = [
        {**copy.deepcopy(GOOD), "draft_key": "k-a", "priority": "P0", "priority_reason": "costly", **CARD},
        {
            **copy.deepcopy(GOOD),
            "draft_key": "k-b",
            "title": "Quantity limit, again",
            "priority": "P0",
            "priority_reason": "costly",
        },
        {**copy.deepcopy(GOOD), "draft_key": "k-c", "title": "Quantity limit, unrated"},
    ]
    _accept(fixture_ws, fixture_source_copy, drafts)
    statements = compute(fixture_ws)["store"]["statements"]
    assert statements["by_priority"] == {"P0": 2, "P1": 0, "P2": 0, "unrated": 1}
    assert statements["with_rule_card"] == 1


# -- 4.1 digest, 4.2 facts, 4.3 sidecar ------------------------------------------------------------------


def test_digest_carries_priority_and_card_for_a_reviser(fixture_ws, fixture_source_copy):
    from derive_spec.context import render_text

    (sid,) = _accept(fixture_ws, fixture_source_copy, [CARDED_P0])
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    digest = next(s for s in bundle["existing_statements"] if s["id"] == sid)
    assert digest["priority"] == "P0" and digest["rule_card"] == CARD
    text = render_text(bundle)
    assert f'- {sid} [P0] "Quantity limit"' in text
    assert f"    suspected defect: {CARD['suspected_defect']}" in text


def test_older_bundle_digest_renders_unchanged(fixture_ws, fixture_source_copy):
    from derive_spec.context import render_text

    (sid,) = _accept(fixture_ws, fixture_source_copy, [CARDED_P0])
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    for st in bundle["existing_statements"]:
        st.pop("priority", None)
        st.pop("rule_card", None)
    text = render_text(bundle)
    assert f'- {sid} "Quantity limit"' in text
    assert "suspected defect:" not in text and "rule card:" not in text


def test_facts_list_current_and_earlier_defects(fixture_ws, fixture_source_copy, fixture_index):
    from derive_spec.proposal import facts

    (sid,) = _accept(fixture_ws, fixture_source_copy, [CARDED_P0])
    revised = {
        **copy.deepcopy(CARDED_P0),
        "draft_key": f"revise:{sid}",
        "suspected_defect": "A refused order leaves no record; a refusal log is probably intended.",
    }
    _accept(fixture_ws, fixture_source_copy, [revised])
    st = facts(fixture_ws, fixture_index, "order", "place-order")["statements"][0]
    assert st["priority"]["value"] == "P0"
    assert st["rule_card"]["suspected_defect"] == revised["suspected_defect"]
    assert st["suspected_defects"] == [revised["suspected_defect"], CARD["suspected_defect"]]


def test_sidecar_carries_priority_and_card(fixture_ws, fixture_source_copy):
    import json

    from .test_statement_basis import _render

    ids = _accept(
        fixture_ws,
        fixture_source_copy,
        [CARDED_P0, {**copy.deepcopy(GOOD), "draft_key": "k-old", "title": "Quantity limit, old"}],
    )
    ledger = Ledger.load(fixture_ws)  # the second entry reads like one written before priority existed
    ledger.entries[ids[1]].pop("priority", None)
    ledger.save(fixture_ws)
    assert _render(fixture_ws, fixture_source_copy).exit_code == 0
    trace = json.loads((fixture_ws.traceability_dir / "order" / "place-order.json").read_text())
    by_id = {r["id"]: r for r in trace["requirements"]}
    assert by_id[ids[0]]["priority"]["value"] == "P0" and by_id[ids[0]]["rule_card"] == CARD
    assert by_id[ids[1]]["priority"]["value"] == "unrated" and by_id[ids[1]]["rule_card"] == {}


# -- 5.x plan checks and rendering -----------------------------------------------------------------------


def _package(ws, src, first: dict, second: dict | None = None) -> None:
    from .test_proposal import SECOND

    bundle = build_bundle(ws, src)
    result = submit_sub(ws, src, bundle["bundle_id"], [first, second or copy.deepcopy(SECOND)])
    assert [a["id"] for a in result["accepted"]] == ["ORD-001", "ORD-002"], result


def _plan(**changes) -> dict:
    from .test_proposal import PLAN

    return {**copy.deepcopy(PLAN), **changes}


FIX_FOR_ORD_001 = {
    "fix": "A quantity of zero is refused with the positive-quantity message.",
    "today": "A quantity of zero passes the largest-quantity check.",
    "statement_ids": ["ORD-001"],
}
DEFECTED = {**copy.deepcopy(GOOD), "suspected_defect": CARD["suspected_defect"]}


def _plan_codes(ws, plan) -> dict[str, list]:
    from derive_spec.proposal import submit_plan

    out: dict[str, list] = {}
    for f in submit_plan(ws, plan, dry_run=True)["findings"]:
        out.setdefault(f["code"], []).append(f.get("element"))
    return out


def test_unanswered_suspected_defect_fails_the_plan(fixture_ws, fixture_source_copy):
    _package(fixture_ws, fixture_source_copy, DEFECTED)
    assert "ORD-001" in _plan_codes(fixture_ws, _plan()).get("E_PLAN_GAPS", [])
    assert "E_PLAN_GAPS" not in _plan_codes(fixture_ws, _plan(planned_fixes=[FIX_FOR_ORD_001]))


def test_defect_dropped_by_a_revision_still_needs_an_answer(fixture_ws, fixture_source_copy):
    _package(fixture_ws, fixture_source_copy, DEFECTED)
    _accept(fixture_ws, fixture_source_copy, [{**copy.deepcopy(GOOD), "draft_key": "revise:ORD-001"}])
    assert "ORD-001" in _plan_codes(fixture_ws, _plan()).get("E_PLAN_GAPS", [])


def _render_package(ws, src, plan) -> dict[str, str]:
    from derive_spec.proposal import submit_plan

    from .test_proposal import render

    assert submit_plan(ws, plan)["stored"]
    assert render(ws, src).exit_code == 0
    base = ws.root / "openspec/changes/derive-order-place-order"
    return {
        "proposal": (base / "proposal.md").read_text(),
        "design": (base / "design.md").read_text(),
        "spec": (base / "specs/order/place-order/spec.md").read_text(),
    }


def _core_words(proposal: str) -> int:
    core = ""
    for sect in ("## Why", "## What Changes", "## Capabilities", "## Impact"):
        core += proposal.split(sect, 1)[-1].split("\n## ", 1)[0] + " "
    return len(core.split())


P0_GOOD = {
    **copy.deepcopy(GOOD),
    "priority": "P0",
    "priority_reason": "an oversized order is costly to reverse",
}
SECOND_DECISION = {
    "question": "Should the positive-quantity message name the smallest quantity?",
    "why_it_matters": "Customers who order nothing do not learn what they may order.",
    "options": ["Keep the message", "Name the smallest quantity"],
    "recommendation": "Keep the message",
    "statement_ids": ["ORD-002"],
}


def test_contract_lists_p0_requirements_with_their_pointers(fixture_ws, fixture_source_copy):
    from .test_proposal import SECOND

    second = {
        **copy.deepcopy(SECOND),
        "priority": "P0",
        "priority_reason": "a refused order must be explained",
    }
    _package(fixture_ws, fixture_source_copy, P0_GOOD, second)
    plan = _plan(decisions=_plan()["decisions"] + [SECOND_DECISION], planned_fixes=[FIX_FOR_ORD_001])
    out = _render_package(fixture_ws, fixture_source_copy, plan)["proposal"]
    assert out.index("## What Changes") < out.index("## Behavior Contract") < out.index("## Capabilities")
    section = out.split("## Behavior Contract", 1)[1].split("\n## ", 1)[0]
    assert "- Quantity limit *Planned fix F1 changes this.*" in section
    assert "- Quantity must be positive *Decisions 1 and 2 may change this.*" in section


def test_no_p0_renders_no_contract_and_the_core_length_is_unchanged(fixture_ws, fixture_source_copy):
    _package(fixture_ws, fixture_source_copy, copy.deepcopy(GOOD))
    plain = _render_package(fixture_ws, fixture_source_copy, _plan())["proposal"]
    assert "## Behavior Contract" not in plain
    _accept(fixture_ws, fixture_source_copy, [{**copy.deepcopy(P0_GOOD), "draft_key": "revise:ORD-001"}])
    contracted = _render_package(fixture_ws, fixture_source_copy, _plan())["proposal"]
    assert "## Behavior Contract" in contracted
    assert _core_words(plain) == _core_words(contracted)


def _check(ws) -> dict[str, list]:
    from derive_spec.proposal import check

    out: dict[str, list] = {}
    for f in check(ws, ws.root, "order", "place-order", "derive-order-place-order"):
        out.setdefault(f.code, []).append(f)
    return out


def test_contract_checks(fixture_ws, fixture_source_copy):
    _package(fixture_ws, fixture_source_copy, P0_GOOD)
    _render_package(fixture_ws, fixture_source_copy, _plan())
    found = _check(fixture_ws)
    assert "ORD-001" in found["P_CONTRACT_UNREVIEWED"][0].message
    assert "1 requirement(s) have no priority" in found["P_PRIORITY_UNRATED"][0].message  # ORD-002
    assert "P_P0_SHARE" in found  # 1 of 2 is over the default 0.25
    assert "P_CONTRACT_SECTION" not in found and "P_CONTRACT_NEEDS_EDITS" not in found
    # a person makes ORD-002 P0 after the render: the contract is stale until re-rendered
    ok = _review(fixture_ws, "set", "ORD-002", "--status", "needs-edits", "--by", "ana", "--priority", "P0")
    assert ok.exit_code == 0
    found = _check(fixture_ws)
    assert "ORD-002" in found["P_CONTRACT_SECTION"][0].message
    assert [f.element for f in found["P_CONTRACT_NEEDS_EDITS"]] == ["ORD-002"]
    _render_package(fixture_ws, fixture_source_copy, _plan())
    assert "P_CONTRACT_SECTION" not in _check(fixture_ws)


def test_p0_share_follows_the_setting(fixture_ws, fixture_source_copy):
    from .test_proposal import SECOND

    second = {
        **copy.deepcopy(SECOND),
        "priority": "P0",
        "priority_reason": "a refused order must be explained",
    }
    _package(fixture_ws, fixture_source_copy, P0_GOOD, second)
    _render_package(fixture_ws, fixture_source_copy, _plan())
    assert "P_P0_SHARE" in _check(fixture_ws)
    (fixture_ws.root / "derive-spec.yaml").write_text("p0_share_max: 1\n", encoding="utf-8")
    assert "P_P0_SHARE" not in _check(fixture_ws)
    (fixture_ws.root / "derive-spec.yaml").write_text("p0_share_max: 2\n", encoding="utf-8")
    from typer.testing import CliRunner

    from derive_spec.cli import app

    out = CliRunner().invoke(
        app, ["proposal", "check", "--module", "order", "--fp", "place-order", "--root", str(fixture_ws.root)]
    )
    assert out.exit_code == 2 and "p0_share_max" in out.output


def test_rule_details_render_and_spec_stays_byte_identical(fixture_ws, fixture_source_copy):
    _package(fixture_ws, fixture_source_copy, {**copy.deepcopy(GOOD), **copy.deepcopy(CARD)})
    plan = _plan(planned_fixes=[FIX_FOR_ORD_001])
    carded = _render_package(fixture_ws, fixture_source_copy, plan)
    details = carded["design"].split("## Rule Details", 1)[1].split("\n## ", 1)[0]
    assert "### Quantity limit" in details and "### Quantity must be positive" not in details
    assert "- **Example (illustrative values):** Given an order for 150 units; when it is placed;" in details
    assert "| Largest quantity accepted | 100 |" in details
    assert "  - a quantity of exactly 100 is accepted" in details
    assert "- **Suspected defect:** answered by planned fix F1." in details
    assert carded["design"].index("## Planned Fixes") < carded["design"].index("## Rule Details")
    ledger = Ledger.load(fixture_ws)
    ledger.entries["ORD-001"].pop("rule_card")
    ledger.save(fixture_ws)
    plain = _render_package(fixture_ws, fixture_source_copy, plan)
    assert "## Rule Details" not in plain["design"]
    assert plain["spec"] == carded["spec"]


# -- 7.1 end to end on the fixture (render --gate needs the real openspec CLI) -----------------------------


@pytest.mark.openspec
def test_end_to_end_priority_card_contract_and_gate(fixture_ws, fixture_source_copy):
    import json
    import subprocess

    from typer.testing import CliRunner

    from derive_spec.cli import app
    from derive_spec.proposal import submit_plan

    from .test_proposal import SECOND

    ws, src = fixture_ws, fixture_source_copy
    subprocess.run(
        ["openspec", "init", "--tools", "none", "--no-animation"], cwd=ws.root, capture_output=True
    )
    second = {**copy.deepcopy(SECOND), "priority": "P1", "edge_cases": ["a quantity of zero is refused"]}
    bundle = build_bundle(ws, src)
    dry = _dry_run(ws, src, bundle["bundle_id"], [CARDED_P0, second])
    assert not dry["rejected"] and [a["priority"] for a in dry["accepted"]] == ["P0", "P1"]
    real = submit_sub(ws, src, bundle["bundle_id"], [CARDED_P0, second])
    assert [a["id"] for a in real["accepted"]] == ["ORD-001", "ORD-002"], real
    _accept(ws, src, [{**copy.deepcopy(SECOND), "draft_key": "revise:ORD-002", "priority": "P1"}])
    assert rule_card_of(Ledger.load(ws).entries["ORD-002"]) == {}
    assert _review(ws, "set", "ORD-001", "--status", "accepted", "--by", "ana").exit_code == 0

    plan = _plan(planned_fixes=[FIX_FOR_ORD_001])
    assert submit_plan(ws, plan)["stored"]
    rendered = CliRunner().invoke(
        app, ["render", "--gate", "--json", "--source-root", str(src), "--root", str(ws.root)]
    )
    out = json.loads(rendered.stdout)
    assert out["gate"]["ok"], json.dumps(out["gate"], indent=1)[:2000]
    base = ws.root / "openspec/changes/derive-order-place-order"
    proposal, design = (base / "proposal.md").read_text(), (base / "design.md").read_text()
    assert (
        "## Behavior Contract" in proposal and "- Quantity limit *Planned fix F1 changes this.*" in proposal
    )
    assert "### Quantity limit" in design.split("## Rule Details", 1)[1]
    assert "### Quantity must be positive" not in design.split("## Rule Details", 1)[1].split("\n## ", 1)[0]
    trace = json.loads((ws.traceability_dir / "order" / "place-order.json").read_text())
    by_id = {r["id"]: r for r in trace["requirements"]}
    assert by_id["ORD-001"]["priority"]["value"] == "P0" and by_id["ORD-002"]["priority"]["value"] == "P1"

    checked = CliRunner().invoke(
        app,
        ["proposal", "check", "--module", "order", "--fp", "place-order", "--json", "--root", str(ws.root)],
    )
    found = json.loads(checked.stdout)
    assert checked.exit_code == 0 and found["summary"]["errors"] == 0, found["findings"]
    contract_codes = {
        f["code"] for f in found["findings"] if f["code"].startswith(("P_CONTRACT", "P_PRIORITY", "P_P0"))
    }
    # 1 of 2 is P0; reviewed, rated, rendered — and not yet checked by the P0 panel (change B)
    assert contract_codes == {"P_P0_SHARE", "P_P0_PANEL_MISSING"}
