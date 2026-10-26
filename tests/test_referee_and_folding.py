"""Change B: the host-agent citation referee and P0 panel, folding duplicates, and the judge priority
question — verdicts are advisory, folds are agent decisions, and the judge's priority counts only when asked."""

import copy

from derive_spec.store import Ledger, panel_of, priority_of, referee_of, statement_check, upsert_statement
from derive_spec.workspace import Workspace

PURPOSE = "A real purpose for this feature package, long enough to pass."
EV = {"file": "a.java", "start_line": 1, "end_line": 2, "symbol": "m", "anchors": ["x"]}


def _stmt(title="Rule one", requirement="The system SHALL do the thing."):
    return {
        "id": "TBD",
        "module": "order",
        "feature_package": "place-order",
        "kind": "rule",
        "title": title,
        "requirement": requirement,
        "scenarios": [{"name": "n", "when": "w", "then": "t"}],
        "evidence": [dict(EV)],
    }


def _ws(tmp_path) -> Workspace:
    ws = Workspace(tmp_path)
    ws.state.mkdir(parents=True)
    return ws


# -- 1.1 check hash, current verdicts, revision clearing -------------------------------------------------


def test_check_changes_with_the_statement_and_nothing_else():
    st = _stmt()
    same = {**copy.deepcopy(st), "gaps": ["a question"], "id": "ORD-001"}
    assert statement_check(st) == statement_check(same)  # gaps and ids are not what a referee judges
    for change in (
        {"title": "Rule two"},
        {"requirement": "The system SHALL do another thing."},
        {"scenarios": [{"name": "n", "when": "w2", "then": "t"}]},
        {"evidence": [{**EV, "end_line": 3}]},
    ):
        assert statement_check({**st, **change}) != statement_check(st), change


def test_only_current_verdicts_are_read():
    st = _stmt()
    check = statement_check(st)
    entry = {
        "referee": {"verdict": "confirmed", "check": check},
        "p0_panel": {
            "1": {"p0_justified": True, "check": check},
            "2": {"p0_justified": True, "check": "old"},
        },
    }
    assert referee_of(entry, st)["verdict"] == "confirmed"
    assert list(panel_of(entry, st)) == ["1"]
    changed = {**st, "requirement": "The system SHALL do something else."}
    assert referee_of(entry, changed) is None and panel_of(entry, changed) == {}


def test_revision_clears_referee_panel_and_judge_priority(tmp_path):
    ws = _ws(tmp_path)
    ledger = Ledger.load(ws)
    sid = upsert_statement(ws, ledger, _stmt(), "k1", purpose=PURPOSE)
    entry = ledger.entries[sid]
    entry["referee"] = {"verdict": "confirmed", "check": "x"}
    entry["p0_panel"] = {"1": {"p0_justified": True, "check": "x"}}
    entry["judge_priority"] = {"label": "P0", "model": "nimble"}
    upsert_statement(ws, ledger, _stmt("Rule one, revised"), "k1", purpose=PURPOSE)
    entry = Ledger.load(ws).entries[sid]
    for key in ("referee", "p0_panel", "judge_priority"):
        assert key not in entry, key
    assert {"referee", "p0_panel", "judge_priority"} <= set(entry["history"][-1]["cleared"])


# -- 1.2 judge priority fallback and the setting ---------------------------------------------------------


def test_priority_precedence_with_and_without_the_judge():
    judged = {"label": "P0", "model": "nimble"}
    only_judge = {"judge_priority": judged}
    assert priority_of(only_judge)["value"] == "unrated"  # default off
    assert priority_of(only_judge, judge_counts=True) == {
        "value": "P0",
        "reason": "judge nimble",
        "source": "judge",
    }
    drafted = {"priority": {"value": "P1", "reason": "", "source": "drafted"}, "judge_priority": judged}
    assert priority_of(drafted, judge_counts=True)["value"] == "P1"  # drafted wins over the judge
    person = {**drafted, "review": {"status": "accepted", "priority": "P2", "priority_reason": "display"}}
    assert priority_of(person, judge_counts=True) == {"value": "P2", "reason": "display", "source": "review"}


def test_non_boolean_setting_is_a_usage_error(tmp_path):
    from typer.testing import CliRunner

    from derive_spec.cli import app

    ws = _ws(tmp_path)
    (tmp_path / "derive-spec.yaml").write_text("judge_priority_counts: maybe\n", encoding="utf-8")
    out = CliRunner().invoke(app, ["review", "list", "--root", str(ws.root)])
    assert out.exit_code == 2 and "judge_priority_counts" in out.output
    (tmp_path / "derive-spec.yaml").write_text("judge_priority_counts: true\n", encoding="utf-8")
    assert CliRunner().invoke(app, ["review", "list", "--root", str(ws.root)]).exit_code == 0


# -- 2.2 briefs ------------------------------------------------------------------------------------------

import json  # noqa: E402
from pathlib import Path  # noqa: E402

from derive_spec.index import Index, Symbol  # noqa: E402

from .conftest import build_bundle, submit_sub  # noqa: E402
from .test_phase4 import GOOD  # noqa: E402

IMPL = "src/main/java/com/acme/shop/service/impl/OrderServiceImpl.java"


def _package(ws, src, *drafts):
    from .test_proposal import SECOND

    bundle = build_bundle(ws, src)
    result = submit_sub(
        ws, src, bundle["bundle_id"], list(drafts) or [copy.deepcopy(GOOD), copy.deepcopy(SECOND)]
    )
    assert not result["rejected"], result["rejected"]
    return [a["id"] for a in result["accepted"]]


def _briefs(ws, src, **kw):
    from derive_spec.referee import briefs

    return briefs(ws, Index.load(ws.index_dir / "index.json"), src, **kw)


def test_briefs_cover_unrefereed_statements_and_hide_everything_else(fixture_ws, fixture_source_copy):
    _package(fixture_ws, fixture_source_copy)  # ORD-002 carries a gap
    items = _briefs(fixture_ws, fixture_source_copy)
    assert [(b["kind"], b["statement_id"]) for b in items] == [("referee", "ORD-001"), ("referee", "ORD-002")]
    text = json.dumps(items)
    from .test_proposal import SECOND

    assert SECOND["gaps"][0] not in text
    for key in ('"gaps"', '"judge"', '"quality"', '"review"', '"priority_reason"'):
        assert key not in text, key
    one = items[0]
    assert set(one) == {
        "kind",
        "statement_id",
        "check",
        "title",
        "requirement",
        "scenarios",
        "source_root",
        "evidence",
        "question",
        "answer",
    }


def test_short_method_is_shown_whole_with_cited_lines_marked(fixture_ws, fixture_source_copy):
    _package(fixture_ws, fixture_source_copy, copy.deepcopy(GOOD))
    view = _briefs(fixture_ws, fixture_source_copy)[0]["evidence"][0]
    assert view["shown"] == "whole method"
    assert view["lines"][0][:2] == [58, "    @Override"] and view["lines"][-1][0] == 81
    assert [n for n, _, role in view["lines"] if role == "cited"] == [64, 65]


def _long_method_index(tmp_path):
    body = [
        "class Big {",
        "  @Transactional",
        "  public void run(int qty,",
        "                  String who) {",
    ]
    body += [f"    step({i});" for i in range(20)]
    body += ['    log("not a { brace");', "    if (qty > 0", "        && who != null) {"]
    body += [f"      work({i});" for i in range(50)]
    body += ["      save(qty);", "    }", "  }", "}"]
    (tmp_path / "src").mkdir()
    (tmp_path / "src/Big.java").write_text("\n".join(body) + "\n", encoding="utf-8")
    end = len(body) - 1
    sym = Symbol(
        id="java:method:Big.run:void(int,java.lang.String)",
        file="src/Big.java",
        lang="java",
        kind="method",
        name="run",
        start=2,
        end=end,
        names=["run", "Big#run"],
    )
    return Index(cpg_id="t", symbols=[sym]), body


def test_long_method_is_shown_by_structure(tmp_path):
    from derive_spec.referee import range_view

    index, body = _long_method_index(tmp_path)
    save = body.index("      save(qty);") + 1
    view = range_view(
        index, tmp_path, {"file": "src/Big.java", "start_line": save, "end_line": save, "symbol": "Big#run"}
    )
    assert view["shown"] == "structure"
    roles = {n: role for n, _, role in view["lines"]}
    assert roles[save] == "cited" and roles[save - 5] == "context" and save - 6 not in roles
    if_line = body.index("    if (qty > 0") + 1
    assert (
        roles[2] == "structure" and roles[3] == "structure" and roles[4] == "structure"
    )  # annotation + signature
    assert roles[if_line] == "structure" and roles[if_line + 1] == "structure"  # a two-line condition
    string_line = body.index('    log("not a { brace");') + 1
    assert string_line not in roles  # a brace inside a string opens nothing


def test_properties_citation_gets_plain_context(fixture_ws, fixture_source_copy):
    from derive_spec.referee import range_view

    index = Index.load(fixture_ws.index_dir / "index.json")
    ev = {
        "file": "src/main/resources/shop.properties",
        "start_line": 2,
        "end_line": 2,
        "symbol": "prop:shop.discount.threshold",
    }
    view = range_view(index, fixture_source_copy, ev)
    roles = {n: r for n, _, r in view["lines"]}
    assert "shown" not in view and roles[2] == "cited" and roles[1] == "context"
    assert set(roles) == set(range(1, min(7, max(roles)) + 1))  # cited ±5, clipped to the file


def test_p0_statements_get_two_panel_slots_and_all_rebriefs(fixture_ws, fixture_source_copy):
    from derive_spec.referee import record

    p0 = {
        **copy.deepcopy(GOOD),
        "priority": "P0",
        "priority_reason": "an oversized order is costly to reverse",
    }
    _package(fixture_ws, fixture_source_copy, p0)
    items = _briefs(fixture_ws, fixture_source_copy)
    assert [(b["kind"], b.get("slot")) for b in items] == [
        ("referee", None),
        ("p0-panel", 1),
        ("p0-panel", 2),
    ]
    panel = items[1]
    assert panel["priority"] == "P0" and panel["priority_reason"].startswith("an oversized")
    assert "p0_justified" in panel["questions"] and "faithful" in panel["questions"]
    answer = {**panel["answer"], "reason": "costly", "by": "panel-a"}
    assert record(fixture_ws, fixture_source_copy, {"answers": [answer]})["ok"]
    left = [(b["kind"], b.get("slot")) for b in _briefs(fixture_ws, fixture_source_copy)]
    assert left == [("referee", None), ("p0-panel", 2)]  # slot 2 never sees slot 1's answer
    assert len(_briefs(fixture_ws, fixture_source_copy, all_=True)) == 3


# -- 2.3 record -------------------------------------------------------------------------------------------


def _referee_answer(brief, **change):
    return {
        **brief["answer"],
        "verdict": "confirmed",
        "reason": "the code does this",
        "by": "referee-a",
        **change,
    }


def _verdict(ws, sid):
    return Ledger.load(ws).entries[sid].get("referee")


def test_record_stores_a_verdict_and_replaces_an_earlier_one(fixture_ws, fixture_source_copy):
    from derive_spec.referee import record

    _package(fixture_ws, fixture_source_copy, copy.deepcopy(GOOD))
    brief = _briefs(fixture_ws, fixture_source_copy)[0]
    assert record(fixture_ws, fixture_source_copy, {"answers": [_referee_answer(brief)]})["ok"]
    assert _verdict(fixture_ws, "ORD-001")["verdict"] == "confirmed"
    refute = _referee_answer(brief, verdict="refuted", reason="the check is on the total, not the quantity")
    assert record(fixture_ws, fixture_source_copy, {"answers": [refute]})["ok"]
    assert _verdict(fixture_ws, "ORD-001")["verdict"] == "refuted"
    assert _briefs(fixture_ws, fixture_source_copy) == []  # current verdict: nothing left to brief


def test_stale_answer_is_refused(fixture_ws, fixture_source_copy):
    from derive_spec.referee import record

    _package(fixture_ws, fixture_source_copy, copy.deepcopy(GOOD))
    brief = _briefs(fixture_ws, fixture_source_copy)[0]
    revised = {**copy.deepcopy(GOOD), "draft_key": "revise:ORD-001", "title": "Quantity limit, revised"}
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    assert not submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [revised])["rejected"]
    result = record(fixture_ws, fixture_source_copy, {"answers": [_referee_answer(brief)]})
    assert not result["ok"] and result["refused"][0]["findings"][0]["code"] == "E_REFEREE_STALE"
    assert _verdict(fixture_ws, "ORD-001") is None


def _codes(result):
    return [f["code"] for item in result["refused"] for f in item["findings"]]


def test_corrected_location_must_quote_the_source(fixture_ws, fixture_source_copy):
    from derive_spec.referee import record

    _package(fixture_ws, fixture_source_copy, copy.deepcopy(GOOD))
    brief = _briefs(fixture_ws, fixture_source_copy)[0]
    limits = "src/main/java/com/acme/shop/constants/Limits.java"
    good = _referee_answer(
        brief,
        verdict="wrong-citation",
        corrected_location=f"{limits}:5-5",
        corrected_anchors=["public static final int MAX_QTY = 100;"],
    )
    for bad in (
        {**good, "corrected_location": "src/Nope.java:1-2"},
        {**good, "corrected_location": f"{limits}:5-900"},
        {**good, "corrected_anchors": ["MAX_QTY = 500"]},
        {**good, "corrected_location": "../../etc/hosts:1-1"},
    ):
        result = record(fixture_ws, fixture_source_copy, {"answers": [bad]})
        assert _codes(result) == ["E_REFEREE_LOCATION"], bad
    assert record(fixture_ws, fixture_source_copy, {"answers": [good]})["ok"]  # another file is fine
    assert _verdict(fixture_ws, "ORD-001")["corrected_location"] == f"{limits}:5-5"


def test_mixed_input_records_the_valid_answers(fixture_ws, fixture_source_copy):
    from derive_spec.referee import record

    _package(fixture_ws, fixture_source_copy, copy.deepcopy(GOOD))
    brief = _briefs(fixture_ws, fixture_source_copy)[0]
    unknown = {**_referee_answer(brief), "statement_id": "ORD-777"}
    result = record(fixture_ws, fixture_source_copy, {"answers": [_referee_answer(brief), unknown]})
    assert not result["ok"] and [r["statement_id"] for r in result["recorded"]] == ["ORD-001"]
    assert _codes(result) == ["E_REFEREE_UNKNOWN"]
    assert _verdict(fixture_ws, "ORD-001")["verdict"] == "confirmed"


# -- 2.4 CLI ---------------------------------------------------------------------------------------------


def test_cli_briefs_out_and_record(fixture_ws, fixture_source_copy, tmp_path):
    from typer.testing import CliRunner

    from derive_spec.cli import app

    _package(fixture_ws, fixture_source_copy)
    root = ["--root", str(fixture_ws.root), "--source-root", str(fixture_source_copy)]
    out_dir = tmp_path / "briefs"
    res = CliRunner().invoke(app, ["referee", "briefs", "--out", str(out_dir), "--json", *root])
    assert res.exit_code == 0, res.output
    data = json.loads(res.stdout)
    assert data["referee"] == 2 and len(data["files"]) == 2 and len(list(out_dir.iterdir())) == 2
    brief = json.loads(Path(data["files"][0]).read_text())
    payload = json.dumps({"answers": [_referee_answer(brief), {**_referee_answer(brief), "check": "0" * 64}]})
    rec = CliRunner().invoke(app, ["referee", "record", "--stdin", "--json", *root], input=payload)
    assert rec.exit_code == 1 and len(json.loads(rec.stdout)["recorded"]) == 1


# -- 3.1 queue, 3.2 check, 3.3 facts / sidecar / metrics ---------------------------------------------------

P0_GOOD = {
    **copy.deepcopy(GOOD),
    "priority": "P0",
    "priority_reason": "an oversized order is costly to reverse",
}


def _answer_all(ws, src, referee=None, panel=None):
    """Answer every open brief: referee answers get ``referee`` overrides, panel answers ``panel[slot]``."""
    from derive_spec.referee import record

    answers = []
    for b in _briefs(ws, src):
        if b["kind"] == "referee":
            answers.append(_referee_answer(b, **(referee or {})))
        else:
            answers.append(
                {
                    **b["answer"],
                    "reason": "checked",
                    "by": f"panel-{b['slot']}",
                    **(panel or {}).get(b["slot"], {}),
                }
            )
    result = record(ws, src, {"answers": answers})
    assert result["ok"], result["refused"]


def _queue_item(ws, sid):
    from derive_spec.review import review_queue

    return next(i for i in review_queue(ws) if i["id"] == sid)


def test_disputes_go_to_rank_zero_and_leave_status_alone(fixture_ws, fixture_source_copy):
    _package(fixture_ws, fixture_source_copy, copy.deepcopy(P0_GOOD))
    status = Ledger.load(fixture_ws).entries["ORD-001"]["status"]
    _answer_all(
        fixture_ws,
        fixture_source_copy,
        referee={"verdict": "refuted", "reason": "the check is on the total", "injection_suspected": True},
        panel={2: {"faithful": False}},
    )
    item = _queue_item(fixture_ws, "ORD-001")
    assert item["rank"] == 0 and item["urgency"] == "high"
    assert "referee: refuted — the check is on the total" in item["reason"]
    assert "P0 check failed (slot 2: not faithful)" in item["reason"]
    assert "instruction-shaped text suspected" in item["reason"]
    assert Ledger.load(fixture_ws).entries["ORD-001"]["status"] == status


def test_wrong_citation_reason_names_the_location(fixture_ws, fixture_source_copy):
    _package(fixture_ws, fixture_source_copy, copy.deepcopy(GOOD))
    limits = "src/main/java/com/acme/shop/constants/Limits.java"
    _answer_all(
        fixture_ws,
        fixture_source_copy,
        referee={
            "verdict": "wrong-citation",
            "corrected_location": f"{limits}:5-5",
            "corrected_anchors": ["MAX_QTY = 100"],
        },
    )
    assert f"referee: wrong citation, see {limits}:5-5" in _queue_item(fixture_ws, "ORD-001")["reason"]


def test_stale_verdict_no_longer_flags(fixture_ws, fixture_source_copy):
    _package(fixture_ws, fixture_source_copy, copy.deepcopy(GOOD))
    _answer_all(fixture_ws, fixture_source_copy, referee={"verdict": "refuted"})
    ledger = Ledger.load(fixture_ws)
    ledger.entries["ORD-001"]["referee"]["check"] = "0" * 64  # as if the statement had changed since
    ledger.save(fixture_ws)
    assert _queue_item(fixture_ws, "ORD-001")["rank"] == 3


def _plan_check(ws, src):
    from derive_spec.proposal import check, submit_plan

    from .test_proposal import PLAN, render

    assert submit_plan(ws, copy.deepcopy(PLAN))["stored"]
    assert render(ws, src).exit_code == 0
    out: dict[str, list] = {}
    for f in check(ws, ws.root, "order", "place-order", "derive-order-place-order"):
        out.setdefault(f.code, []).append(f)
    return out


def _second():
    from .test_proposal import SECOND

    return copy.deepcopy(SECOND)


def test_check_reports_referee_and_panel_coverage(fixture_ws, fixture_source_copy):
    _package(fixture_ws, fixture_source_copy, copy.deepcopy(P0_GOOD), _second())
    found = _plan_check(fixture_ws, fixture_source_copy)
    assert "2 requirement(s)" in found["P_REFEREE_MISSING"][0].message
    assert "ORD-001" in found["P_P0_PANEL_MISSING"][0].message
    from derive_spec.referee import record

    slot1 = next(b for b in _briefs(fixture_ws, fixture_source_copy) if b.get("slot") == 1)
    assert record(
        fixture_ws, fixture_source_copy, {"answers": [{**slot1["answer"], "reason": "ok", "by": "p1"}]}
    )["ok"]
    assert (
        "ORD-001" in _plan_check(fixture_ws, fixture_source_copy)["P_P0_PANEL_MISSING"][0].message
    )  # slot 2


def test_disputed_p0_fails_the_check_until_accepted_afterwards(fixture_ws, fixture_source_copy):
    _package(fixture_ws, fixture_source_copy, copy.deepcopy(P0_GOOD), _second())
    from .test_priority_and_rule_cards import _review

    assert _review(fixture_ws, "set", "ORD-001", "--status", "accepted", "--by", "ana").exit_code == 0
    _answer_all(fixture_ws, fixture_source_copy, referee={"verdict": "refuted"})
    found = _plan_check(fixture_ws, fixture_source_copy)
    assert [f.element for f in found["P_CONTRACT_DISPUTED"]] == ["ORD-001"]  # accepted BEFORE the dispute
    assert _review(fixture_ws, "set", "ORD-001", "--status", "accepted", "--by", "ana").exit_code == 0
    assert "P_CONTRACT_DISPUTED" not in _plan_check(fixture_ws, fixture_source_copy)


def test_facts_sidecar_and_metrics_carry_the_verdicts(fixture_ws, fixture_source_copy, fixture_index):
    from derive_spec.metrics import compute
    from derive_spec.proposal import facts

    from .test_statement_basis import _render

    _package(fixture_ws, fixture_source_copy, copy.deepcopy(P0_GOOD), _second())
    _answer_all(fixture_ws, fixture_source_copy, referee={"verdict": "confirmed"})
    fct = {s["id"]: s for s in facts(fixture_ws, fixture_index, "order", "place-order")["statements"]}
    assert fct["ORD-001"]["referee"]["verdict"] == "confirmed" and set(fct["ORD-001"]["p0_panel"]) == {
        "1",
        "2",
    }
    assert fct["ORD-002"]["p0_panel"] == {}
    assert _render(fixture_ws, fixture_source_copy).exit_code == 0
    trace = json.loads((fixture_ws.traceability_dir / "order" / "place-order.json").read_text())
    by_id = {r["id"]: r for r in trace["requirements"]}
    assert by_id["ORD-002"]["referee"]["verdict"] == "confirmed"
    statements = compute(fixture_ws)["store"]["statements"]
    assert statements["by_referee"] == {"confirmed": 2, "refuted": 0, "wrong-citation": 0, "unrefereed": 0}
    assert statements["p0_panel"] == {"passed": 1, "failed": 0, "incomplete": 0}


# -- 4.1 candidates, 4.2 submit (a synthetic workspace: statements stored directly) ------------------------


def _put(ws, ledger, key, module, fp, ranges, title=None, gaps=None, card=None):
    st = {
        "id": "TBD",
        "module": module,
        "feature_package": fp,
        "kind": "rule",
        "title": title or f"Rule {key}",
        "requirement": f"The system SHALL do {key}.",
        "scenarios": [{"name": "n", "when": "w", "then": "t"}],
        "evidence": [
            {"file": f, "start_line": s, "end_line": e, "symbol": "m", "anchors": ["x"]} for f, s, e in ranges
        ],
        **({"gaps": gaps} if gaps else {}),
    }
    return upsert_statement(ws, ledger, st, key, purpose=PURPOSE, rule_card=card)


def _three(tmp_path):
    ws = _ws(tmp_path)
    ledger = Ledger.load(ws)
    a = _put(ws, ledger, "ka", "order", "place-order", [("a.java", 1, 6)])
    b = _put(
        ws,
        ledger,
        "kb",
        "billing",
        "invoice",
        [("a.java", 3, 9)],
        gaps=["Is the invoice copy intended?"],
        card={"suspected_defect": "The copy skips the tax line; including it is probably intended."},
    )
    c = _put(ws, ledger, "kc", "billing", "invoice", [("a.java", 7, 12)])
    return ws, a, b, c


def test_candidates_group_transitively_across_packages(tmp_path):
    from derive_spec.fold import candidates

    ws, a, b, c = _three(tmp_path)
    (group,) = candidates(ws)
    assert [m["id"] for m in group["members"]] == sorted([a, b, c])
    assert {m["package"] for m in group["members"]} == {"order/place-order", "billing/invoice"}
    pairs = {frozenset((o["a"], o["b"])) for o in group["overlaps"]}
    assert pairs == {frozenset((a, b)), frozenset((b, c))}  # a and c never overlap directly
    assert candidates(ws, "shipping") == [] and len(candidates(ws, "order/place-order")) == 1


def test_properties_overlap_and_kept_apart_pairs_are_not_candidates(tmp_path):
    from derive_spec.fold import candidates, submit

    ws = _ws(tmp_path)
    ledger = Ledger.load(ws)
    _put(ws, ledger, "kp1", "order", "place-order", [("messages.properties", 3, 3)])
    _put(ws, ledger, "kp2", "order", "place-order", [("messages.properties", 3, 3)])
    a = _put(ws, ledger, "ka", "order", "place-order", [("a.java", 1, 5)])
    b = _put(ws, ledger, "kb", "order", "place-order", [("a.java", 2, 3)])
    assert [[m["id"] for m in g["members"]] for g in candidates(ws)] == [[a, b]]
    assert submit(ws, {"keep_separate": [{"ids": [a, b], "reason": "two different checks"}]})["ok"]
    assert candidates(ws) == []
    entries = Ledger.load(ws).entries
    assert entries[a]["keep_separate"][0]["id"] == b and entries[b]["keep_separate"][0]["id"] == a


def _fold_codes(result):
    return sorted({f["code"] for f in result["findings"]})


def test_fold_refusals_apply_nothing(tmp_path):
    from derive_spec.fold import submit

    ws, a, b, c = _three(tmp_path)
    before = (ws.state / "ledger.json").read_bytes()
    cases = [
        ({"folds": [{"keep": a, "fold": ["ORD-999"], "reason": "dup"}]}, ["E_FOLD_UNKNOWN"]),
        ({"folds": [{"keep": a, "fold": [a], "reason": "dup"}]}, ["E_FOLD_CONFLICT"]),
        (
            {"folds": [{"keep": a, "fold": [b], "reason": "dup"}, {"keep": c, "fold": [b], "reason": "dup"}]},
            ["E_FOLD_CONFLICT"],
        ),
        ({"folds": [{"keep": a, "fold": [c], "reason": "near, not shared"}]}, ["E_FOLD_NO_OVERLAP"]),
        (
            {"folds": [{"keep": a, "fold": [b], "reason": "dup"}, {"keep": a, "fold": [c], "reason": "dup"}]},
            ["E_FOLD_NO_OVERLAP"],
        ),  # one bad item: the good one is not applied either
        ({"folds": [{"keep": a, "fold": [b]}]}, ["E_SCHEMA"]),  # a reason is required
    ]
    for sub, expected in cases:
        result = submit(ws, sub)
        assert not result["ok"] and _fold_codes(result) == expected, sub
    assert (ws.state / "ledger.json").read_bytes() == before


def test_dry_run_writes_nothing_and_a_fold_keeps_everything_traceable(tmp_path):
    from derive_spec.fold import submit

    ws, a, b, c = _three(tmp_path)
    sub = {"folds": [{"keep": a, "fold": [b], "reason": "the same quantity check"}]}
    before = (ws.state / "ledger.json").read_bytes()
    dry = submit(ws, sub, dry_run=True)
    assert dry["ok"] and dry["applied"][0]["fold"] == [b]
    assert (ws.state / "ledger.json").read_bytes() == before
    assert submit(ws, sub)["ok"]
    entries = Ledger.load(ws).entries
    folded = entries[b]
    assert folded["status"] == "retired" and folded["folded_into"] == a
    assert folded["history"][-1]["by"] == "fold" and folded["history"][-1]["why"].startswith(
        f"folded into {a}"
    )
    item = entries[a]["folded"][0]
    assert item["id"] == b and item["gaps"] == ["Is the invoice copy intended?"]
    assert item["suspected_defect"].startswith("The copy skips the tax line")
    from derive_spec.store import load_doc

    assert [s["id"] for s in load_doc(ws, "billing", "invoice")["statements"]] == [c]
    assert entries[a]["status"] == "verified"  # the kept statement is untouched


# -- 4.3 plan, 4.4 CLI -----------------------------------------------------------------------------------


def test_folded_gaps_stay_before_the_plan(fixture_ws, fixture_source_copy, fixture_index):
    from derive_spec.fold import submit
    from derive_spec.proposal import facts

    from .test_priority_and_rule_cards import FIX_FOR_ORD_001, _plan, _plan_codes

    twin = {
        **copy.deepcopy(GOOD),
        "draft_key": "k-twin",
        "title": "Quantity limit, again",
        "gaps": ["Should an order of exactly 100 be refused?"],
    }
    _package(fixture_ws, fixture_source_copy, copy.deepcopy(GOOD), _second(), twin)
    assert submit(fixture_ws, {"folds": [{"keep": "ORD-001", "fold": ["ORD-003"], "reason": "same check"}]})[
        "ok"
    ]
    assert "ORD-001" in _plan_codes(fixture_ws, _plan()).get("E_PLAN_GAPS", [])
    assert "E_PLAN_GAPS" not in _plan_codes(fixture_ws, _plan(planned_fixes=[FIX_FOR_ORD_001]))
    fct = facts(fixture_ws, fixture_index, "order", "place-order")
    kept = next(s for s in fct["statements"] if s["id"] == "ORD-001")
    assert (
        kept["folded_gaps"] == ["Should an order of exactly 100 be refused?"]
        and kept["folded"][0]["id"] == "ORD-003"
    )
    dropped = next(d for d in fct["dropped"] if d["id"] == "ORD-003")
    assert dropped["reason"].startswith("folded into ORD-001")


def test_cli_fold_candidates_and_submit(tmp_path):
    from typer.testing import CliRunner

    from derive_spec.cli import app

    ws, a, b, c = _three(tmp_path)
    root = ["--root", str(ws.root)]
    res = CliRunner().invoke(app, ["fold", "candidates", "--json", *root])
    assert res.exit_code == 0 and json.loads(res.stdout)["count"] == 1
    bad = json.dumps({"folds": [{"keep": a, "fold": [c], "reason": "near"}]})
    assert (
        CliRunner().invoke(app, ["fold", "--stdin", "--dry-run", "--json", *root], input=bad).exit_code == 1
    )
    good = json.dumps({"folds": [{"keep": a, "fold": [b], "reason": "same check"}]})
    dry = CliRunner().invoke(app, ["fold", "--stdin", "--dry-run", "--json", *root], input=good)
    assert dry.exit_code == 0 and json.loads(dry.stdout)["dry_run"]
    assert CliRunner().invoke(app, ["fold", "--stdin", *root], input=good).exit_code == 0
    assert Ledger.load(ws).entries[b]["status"] == "retired"
    assert CliRunner().invoke(app, ["fold", *root]).exit_code == 2  # neither --stdin nor --file


# -- 5.1 the priority question, 5.2 eval, 5.3 counting and disagreement (injected transport only) ----------


def test_priority_packet_is_requirement_only_with_examples_in_order(fixture_ws, fixture_source_copy):
    from derive_spec.judge import load_priority_examples, priority_packet

    from .test_priority_and_rule_cards import _review

    ids = _package(fixture_ws, fixture_source_copy)
    assert (
        _review(
            fixture_ws, "set", ids[1], "--status", "accepted", "--by", "ana", "--priority", "P0"
        ).exit_code
        == 0
    )
    examples = load_priority_examples(fixture_ws, exclude=ids[0])
    second = _second()
    assert examples["P0"][0] == second["requirement"]  # a person's rating comes before the packaged defaults
    assert len(examples["P0"]) <= 3 and examples["P2"]
    assert (
        second["requirement"] not in load_priority_examples(fixture_ws, exclude=ids[1])["P0"]
    )  # never itself
    packet = priority_packet("The system SHALL do X.", examples, model="nimble")
    assert packet["state"] == {"requirement": "The system SHALL do X."}
    criteria = packet["questions"]["priority"]["criteria"]
    assert set(criteria) == {"P0", "P1", "P2"} and "Examples:" in criteria["P0"]


def test_priority_only_records_the_rating_and_asks_nothing_else(fixture_ws, fixture_source_copy):
    from derive_spec.judge import judge_pending

    from .test_judge import fake_transport

    _package(fixture_ws, fixture_source_copy, {**copy.deepcopy(GOOD), "priority": "P1"})
    status = Ledger.load(fixture_ws).entries["ORD-001"]["status"]
    transport = fake_transport(priority="P0")
    out = judge_pending(fixture_ws, fixture_source_copy, transport=transport, priority_only=True)
    assert (
        [r["priority"]["label"] for r in out] == ["P0"] and "judge" not in out[0] and "quality" not in out[0]
    )
    assert all(set(p["questions"]) == {"priority"} for _, p in transport.calls)
    entry = Ledger.load(fixture_ws).entries["ORD-001"]
    assert entry["judge_priority"]["label"] == "P0" and entry["status"] == status
    assert priority_of(entry) == {"value": "P1", "reason": "", "source": "drafted"}  # never overridden
    assert judge_pending(fixture_ws, fixture_source_copy, transport=transport, priority_only=True) == []


def test_eval_priority_is_leave_one_out_and_writes_nothing(fixture_ws, fixture_source_copy):
    from derive_spec.judge import eval_priority

    from .test_judge import fake_transport
    from .test_priority_and_rule_cards import _review

    ids = _package(fixture_ws, fixture_source_copy)
    assert (
        _review(
            fixture_ws, "set", ids[0], "--status", "accepted", "--by", "ana", "--priority", "P0"
        ).exit_code
        == 0
    )
    seen = []

    def judge_says(payload):
        seen.append(payload)
        return "P0"

    transport = fake_transport(priority=judge_says)
    before = (fixture_ws.state / "ledger.json").read_bytes()
    out = eval_priority(fixture_ws, {ids[1]: "P2", ids[0]: "P1"}, transport=transport)  # labels win
    assert out["n"] == 2 and {r["id"]: r["truth"] for r in out["rows"]} == {ids[0]: "P1", ids[1]: "P2"}
    assert out["correct"] == 0 and out["confusion"]["P1"]["P0"] == 1
    for payload in seen:  # no statement is its own example
        own = payload["state"]["requirement"]
        assert own not in json.dumps(payload["questions"])
    assert (fixture_ws.state / "ledger.json").read_bytes() == before


def test_judge_priority_counts_only_when_switched_on(fixture_ws, fixture_source_copy):
    from derive_spec.judge import judge_pending
    from derive_spec.metrics import compute
    from derive_spec.review import review_queue

    from .test_judge import fake_transport

    _package(fixture_ws, fixture_source_copy)  # the plan fixture themes ORD-001 and ORD-002
    judge_pending(
        fixture_ws, fixture_source_copy, transport=fake_transport(priority="P0"), priority_only=True
    )
    assert review_queue(fixture_ws)[0]["priority"] == "unrated"  # default off
    assert compute(fixture_ws)["store"]["statements"]["by_priority"]["unrated"] == 2
    found = _plan_check(fixture_ws, fixture_source_copy)
    assert "P_PRIORITY_UNRATED" in found and "P_P0_PANEL_MISSING" not in found
    (fixture_ws.root / "derive-spec.yaml").write_text("judge_priority_counts: true\n", encoding="utf-8")
    assert review_queue(fixture_ws, judge_counts=True)[0]["priority"] == "P0"
    assert compute(fixture_ws)["store"]["statements"]["by_priority"]["P0"] == 2
    found = _plan_check(fixture_ws, fixture_source_copy)  # re-renders: the judge's P0 enters the contract
    assert "P_PRIORITY_UNRATED" not in found and "ORD-001" in found["P_P0_PANEL_MISSING"][0].message
    proposal = (fixture_ws.root / "openspec/changes/derive-order-place-order/proposal.md").read_text()
    assert "## Behavior Contract" in proposal and "- Quantity limit" in proposal


def test_drafter_and_judge_disagreement_goes_to_review(fixture_ws, fixture_source_copy):
    from derive_spec.judge import judge_pending

    from .test_judge import fake_transport

    _package(fixture_ws, fixture_source_copy, {**copy.deepcopy(GOOD), "priority": "P1"})
    judge_pending(
        fixture_ws, fixture_source_copy, transport=fake_transport(priority="P0"), priority_only=True
    )
    item = _queue_item(fixture_ws, "ORD-001")
    assert item["rank"] <= 1 and "priority disagreement: drafted P1, judge P0" in item["reason"]


# -- 7.1 end to end (render --gate needs the real openspec CLI) -------------------------------------------

import pytest  # noqa: E402


@pytest.mark.openspec
def test_end_to_end_referee_fold_judge_priority_and_gate(fixture_ws, fixture_source_copy, tmp_path):
    import subprocess

    from typer.testing import CliRunner

    from derive_spec.cli import app
    from derive_spec.judge import judge_pending
    from derive_spec.proposal import submit_plan

    from .test_judge import fake_transport
    from .test_priority_and_rule_cards import FIX_FOR_ORD_001, _plan, _plan_codes, _review

    ws, src = fixture_ws, fixture_source_copy
    subprocess.run(
        ["openspec", "init", "--tools", "none", "--no-animation"], cwd=ws.root, capture_output=True
    )
    twin = {
        **copy.deepcopy(GOOD),
        "draft_key": "k-twin",
        "title": "Quantity limit, again",
        "gaps": ["Should an order of exactly 100 be refused?"],
    }
    assert _package(ws, src, copy.deepcopy(P0_GOOD), _second(), twin) == ["ORD-001", "ORD-002", "ORD-003"]
    cli = ["--root", str(ws.root), "--source-root", str(src)]

    # referee: briefs to files, canned answers recorded through the CLI
    out_dir = tmp_path / "briefs"
    res = CliRunner().invoke(app, ["referee", "briefs", "--out", str(out_dir), "--json", *cli])
    data = json.loads(res.stdout)
    assert data["referee"] == 3 and data["panel"] == 2
    answers = []
    for path in sorted(out_dir.iterdir()):
        brief = json.loads(path.read_text())
        base = {**brief["answer"], "reason": "checked against the cited lines", "by": path.stem}
        if brief["kind"] == "referee":
            base["verdict"] = "refuted" if brief["statement_id"] == "ORD-001" else "confirmed"
        answers.append(base)
    rec = CliRunner().invoke(
        app, ["referee", "record", "--stdin", "--json", *cli], input=json.dumps({"answers": answers})
    )
    assert rec.exit_code == 0, rec.stdout

    # fold the twin into ORD-001: dry run first, then for real
    fold = json.dumps(
        {"folds": [{"keep": "ORD-001", "fold": ["ORD-003"], "reason": "the same quantity check"}]}
    )
    dry = CliRunner().invoke(app, ["fold", "--stdin", "--dry-run", "--json", *cli[:2]], input=fold)
    assert dry.exit_code == 0 and Ledger.load(ws).entries["ORD-003"]["status"] != "retired"
    assert CliRunner().invoke(app, ["fold", "--stdin", "--json", *cli[:2]], input=fold).exit_code == 0

    # the judge's priority, on an injected transport (never the network)
    judge_pending(ws, src, transport=fake_transport(priority="P1"), priority_only=True)

    # the folded gap must be answered; then plan, render with the gate, check
    assert "ORD-001" in _plan_codes(ws, _plan()).get("E_PLAN_GAPS", [])
    assert submit_plan(ws, _plan(planned_fixes=[FIX_FOR_ORD_001]))["stored"]
    rendered = CliRunner().invoke(app, ["render", "--gate", "--json", *cli])
    assert json.loads(rendered.stdout)["gate"]["ok"], rendered.stdout[:2000]
    trace = json.loads((ws.traceability_dir / "order" / "place-order.json").read_text())
    by_id = {r["id"]: r for r in trace["requirements"]}
    assert by_id["ORD-001"]["referee"]["verdict"] == "refuted" and set(by_id["ORD-001"]["p0_panel"]) == {
        "1",
        "2",
    }
    assert "ORD-003" not in by_id

    def check_codes():
        res = CliRunner().invoke(
            app,
            [
                "proposal",
                "check",
                "--module",
                "order",
                "--fp",
                "place-order",
                "--json",
                "--root",
                str(ws.root),
            ],
        )
        return res.exit_code, {f["code"] for f in json.loads(res.stdout)["findings"]}

    code, codes = check_codes()
    assert code == 1 and "P_CONTRACT_DISPUTED" in codes  # a refuted P0 nobody accepted
    assert _review(ws, "set", "ORD-001", "--status", "accepted", "--by", "ana").exit_code == 0
    code, codes = check_codes()
    assert code == 0 and "P_CONTRACT_DISPUTED" not in codes and "P_REFEREE_MISSING" not in codes


def test_candidates_need_a_majority_share_of_the_smaller_statement(tmp_path):
    from derive_spec.fold import candidates, submit

    ws = _ws(tmp_path)
    ledger = Ledger.load(ws)
    h1 = _put(ws, ledger, "kh1", "order", "place-order", [("big.java", 1, 30)])
    h2 = _put(
        ws, ledger, "kh2", "order", "place-order", [("big.java", 28, 57)]
    )  # shares 3 helper lines of 30
    d1 = _put(ws, ledger, "kd1", "order", "place-order", [("dup.java", 10, 19)])
    d2 = _put(ws, ledger, "kd2", "order", "place-order", [("dup.java", 5, 29)])  # d1 plus extra context
    assert [[m["id"] for m in g["members"]] for g in candidates(ws)] == [[d1, d2]]
    # the fold guard still accepts any direct overlap, so the agent may fold a pair it found itself
    assert submit(ws, {"folds": [{"keep": h1, "fold": [h2], "reason": "the agent read both"}]}, dry_run=True)[
        "ok"
    ]
