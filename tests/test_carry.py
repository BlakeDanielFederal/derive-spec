"""Answer carry-over: the plan model, citation matching, building the carry, the packet."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from conftest import FakeOpenSpec
from test_handoff import make_run, make_target, tree
from test_reconcile import _add_hand_key, _entry, _req, acceptance_file, edit, move_rule_001, spec_file
from typer.testing import CliRunner

from derive_spec_v2.cli import app
from derive_spec_v2.handoff import run_handoff
from derive_spec_v2.models.carry import (
    MATCH_THRESHOLD,
    CarriedSource,
    CarryItem,
    CarryPlan,
    UnmatchedAnswer,
    carried_rule_ids,
    carry_path,
    load_carry,
    write_carry,
)
from derive_spec_v2.models.disposition import (
    CarriedFrom,
    DispositionEntry,
    append_entries,
    load_store,
    store_path,
)
from derive_spec_v2.models.rules import RuleCard
from derive_spec_v2.packet import build_packet, packet_status, parse_packet
from derive_spec_v2.packet.carry import build_carry, overlap, rule_ranges
from derive_spec_v2.textio import write_text_atomic

# ---------------------------------------------------------------------------
# 1.2 the plan model


def test_the_plan_round_trips(tmp_path: Path) -> None:
    plan = CarryPlan(
        fromRun="/runs/a",
        fromRunId="run-a",
        fingerprint="85b0",
        items=[
            CarryItem(
                ruleId="RULE-031",
                sources=[
                    CarriedSource(
                        key="RULE-026", overlap=1.0, name="Delete", disposition="change", note="404"
                    ),
                    CarriedSource(key="RULE-033", overlap=0.6, judgment="refuted"),
                ],
            )
        ],
        unmatched=[UnmatchedAnswer(key="RULE-040", disposition="skip", note="dying")],
    )
    write_carry(tmp_path, plan)
    assert carry_path(tmp_path).is_file()
    loaded = load_carry(tmp_path)
    assert loaded == plan and loaded.threshold == 0.5
    assert [s.key for s in loaded.by_rule()["RULE-031"].answers()] == ["RULE-026"]
    assert carried_rule_ids(tmp_path) == {"RULE-031"}


def test_no_plan_and_an_unreadable_plan_read_as_none(tmp_path: Path) -> None:
    assert load_carry(tmp_path) is None and carried_rule_ids(tmp_path) == set()
    write_text_atomic(carry_path(tmp_path), "{not json")
    assert load_carry(tmp_path) is None


def test_a_store_written_before_carried_from_still_loads(tmp_path: Path) -> None:
    old = {"entries": [{"ruleId": "RULE-001", "disposition": "keep", "note": "", "at": "", "packet": "x"}]}
    write_text_atomic(store_path(tmp_path), json.dumps(old))
    (entry,) = load_store(tmp_path).entries
    assert entry.carriedFrom is None
    carried = DispositionEntry(
        ruleId="RULE-031",
        disposition="change",
        note="n",
        carriedFrom=CarriedFrom(run="run-a", keys=["RULE-026"]),
    )
    assert DispositionEntry.model_validate_json(carried.model_dump_json()) == carried


# ---------------------------------------------------------------------------
# 1.3 citation ranges and overlap


def card(rule_id: str, name: str, source: str, also: list[str] | None = None, **extra: str) -> RuleCard:
    return RuleCard(
        name=name,
        category="Validation",
        priority="P1",
        source=source,
        plainEnglish="p",
        given=extra.get("given", "g"),
        when=extra.get("when", "w"),
        then=extra.get("then", "t"),
        confidence="High",
        ruleId=rule_id,
        alsoCited=also or [],
    )


def score(a: RuleCard, b: RuleCard) -> float:
    return overlap(rule_ranges(a), rule_ranges(b))


def test_a_renamed_rule_at_the_same_lines_matches() -> None:
    a = card(
        "RULE-012", "Article slug auto-derived from title on creation", "conduit/articles/models.py:72-74"
    )
    b = card("RULE-003", "Slug derived from title", "conduit/articles/models.py:72-74")
    assert score(a, b) == 1.0 >= MATCH_THRESHOLD


def test_distant_lines_in_one_file_do_not_match() -> None:
    a = card("RULE-001", "a", "conduit/articles/views.py:20-25")
    b = card("RULE-002", "b", "conduit/articles/views.py:70-75")
    assert score(a, b) == 0.0


def test_a_different_file_never_matches() -> None:
    a = card("RULE-001", "a", "conduit/articles/views.py:70-75")
    b = card("RULE-002", "b", "conduit/user/views.py:70-75")
    assert score(a, b) == 0.0


def test_a_match_can_come_from_another_sighting() -> None:
    a = card("RULE-001", "a", "conduit/articles/views.py:10-12", also=["conduit/articles/models.py:76-86"])
    b = card("RULE-042", "b", "conduit/articles/models.py:76-89")
    assert score(a, b) == round(11 / 14, 10) or abs(score(a, b) - 11 / 14) < 1e-9
    assert score(a, b) >= MATCH_THRESHOLD


def test_the_threshold_is_half_the_spanned_lines() -> None:
    a = card("RULE-001", "a", "x.py:1-4")
    assert score(a, card("RULE-002", "b", "x.py:3-6")) == 2 / 6  # nearby, not a match
    assert score(a, card("RULE-003", "c", "x.py:2-5")) == 3 / 5  # a match
    assert score(a, card("RULE-004", "d", "x.py:1-8")) == 0.5  # exactly at the threshold
    assert score(card("RULE-005", "e", "x.py:7"), card("RULE-006", "f", "x.py:7-7")) == 1.0  # one line


# ---------------------------------------------------------------------------
# fixtures: runs of one estate with arbitrary catalogs

FINGERPRINT = "85b05287d14abd524badbb67372759b4d533e83a0967496c7a38752aa5eb8ac6"


def make_estate_run(
    parent: Path,
    name: str,
    rules: list[RuleCard],
    *,
    fingerprint: str = FINGERPRINT,
    groups: dict[str, list[str]] | None = None,
    proposed: bool = False,
    partial: bool = False,
    system: str = "conduit",
) -> Path:
    """A grouped run of an estate (default `conduit`), one group per slug (default: all rules in one)."""
    run = parent / name
    groups = groups or {"all": [r.ruleId or "" for r in rules]}
    catalog = {
        "system": system,
        "mode": "lenses",
        "confirmed": [json.loads(r.model_dump_json(by_alias=True)) for r in rules],
        "dataObjects": [],
        "partial": partial,
    }
    if partial:
        catalog["progress"] = {"phase": "refereeing"}
        for rule in catalog["confirmed"]:
            rule["ruleId"] = None
    write_text_atomic(run / "analysis" / "rules_result.json", json.dumps(catalog))
    write_text_atomic(
        run / "analysis" / "GROUPINGS.json",
        json.dumps(
            {
                "groups": [
                    {
                        "name": slug,
                        "slug": slug,
                        "rationale": "r",
                        "capability": slug,
                        "ruleIds": ids,
                        "bootstrap": index == 0,
                    }
                    for index, (slug, ids) in enumerate(groups.items())
                ],
                "verification": {"ok": True},
            }
        ),
    )
    changes = [
        {
            "changeId": f"derive-{slug}",
            "slug": slug,
            "capability": slug,
            "bootstrap": index == 0,
            "status": "gate-passed",
            "ruleIds": ids,
        }
        for index, (slug, ids) in enumerate(groups.items())
    ]
    state = {
        "runId": f"run-{name}",
        "created": "2026-11-06T10:00:00+00:00",
        "system": system,
        "source": "/tmp/conduit",
        "outputDir": str(run),
        "sourceSnapshot": {"files": 30, "loc": 1637, "manifestSha": fingerprint},
        "extract": {"status": "done"},
        "group": {"status": "done"},
        "propose": {"status": "done" if proposed else "pending", "changes": changes if proposed else []},
    }
    write_text_atomic(run / ".derive-spec" / "state.json", json.dumps(state))
    return run


def answer(run: Path, key: str, disposition: str, note: str = "") -> None:
    append_entries(run, [DispositionEntry(ruleId=key, disposition=disposition, note=note)])


# run A (an earlier extraction) and run B (a re-derivation), modelled on the Flask data
RUN_A_RULES = [
    card("RULE-012", "Article slug auto-derived on creation", "conduit/articles/models.py:72-74"),
    card("RULE-017", "Article update is gated to the author", "conduit/articles/views.py:61-67"),
    card(
        "RULE-026",
        "Article delete is author-gated but performs no existence check",
        "conduit/articles/views.py:70-75",
        given="an author",
        when="they delete a missing slug",
        then="the delete is attempted without an existence check",
    ),
    card("RULE-027", "Delete returns 200 with an empty body", "conduit/articles/views.py:71-75"),
    card("RULE-040", "Secret key comes from the environment", "conduit/settings.py:10-12"),
    card("RULE-041", "Comment body is required", "conduit/articles/views.py:120-124"),
]
RUN_B_RULES = [
    card("RULE-003", "Slug derived from title", "conduit/articles/models.py:72-74"),
    card("RULE-015", "Article update timestamp", "conduit/articles/views.py:61-67"),
    card("RULE-017", "Only the author can update an article", "conduit/articles/views.py:61-67"),
    card(
        "RULE-031",
        "Article deletion has no existence or ownership guard",
        "conduit/articles/views.py:70-75",
        given="any authenticated user",
        when="they delete a slug",
        then="the delete runs with no existence or ownership check",
    ),
    card("RULE-050", "Comment body length", "conduit/articles/views.py:122-130"),
    card("RULE-060", "Tags are lowercased", "conduit/articles/models.py:100-104"),
]


def flask_pair(tmp_path: Path, **run_b: object) -> tuple[Path, Path]:
    run_a = make_estate_run(tmp_path, "run-a", RUN_A_RULES)
    run_b_dir = make_estate_run(tmp_path, "run-b", RUN_B_RULES, **run_b)  # type: ignore[arg-type]
    answer(run_a, "RULE-017", "change", "keep 404 for non-owners")
    answer(run_a, "RULE-026", "change", "return 404 for a missing article")
    answer(run_a, "RULE-027", "keep")
    answer(run_a, "RULE-040", "skip", "the new system uses a vault")
    answer(run_a, "RULE-041", "not-sure")
    return run_a, run_b_dir


def sources_of(plan: CarryPlan, rule_id: str) -> list[tuple[str, str | None]]:
    return [(s.key, s.disposition) for s in plan.by_rule()[rule_id].sources]


# ---------------------------------------------------------------------------
# 2.1 the same-source guard


def test_changed_code_is_refused(tmp_path: Path) -> None:
    run_a = make_estate_run(tmp_path, "run-a", RUN_A_RULES)
    run_b = make_estate_run(tmp_path, "run-b", RUN_B_RULES, fingerprint="c41e" + "0" * 60)
    plan, findings = build_carry(run_a, run_b)
    assert plan is None
    (finding,) = findings
    assert finding.code == "E_CARRY_SOURCE_CHANGED" and "85b05287d14a" in finding.message
    assert "c41e00000000" in finding.message
    assert not carry_path(run_b).exists()


def _snapshot_into(run: Path, snapshot: dict) -> None:
    state_file = run / ".derive-spec" / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8"))
    state["sourceSnapshot"] = snapshot
    write_text_atomic(state_file, json.dumps(state))


def test_a_run_fingerprinted_before_the_sort_carries_into_one_after_it(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Run A recorded only the listing-order sha (as flask-realworld did); run B,
    of the same unchanged tree, records the sorted sha and keeps the listing one."""
    from test_extract_pipeline import _tree, reverse_listing

    from derive_spec_v2.extract.pipeline import snapshot_source

    tree = _tree(tmp_path / "legacy", ["alpha", "beta", "gamma"])
    reverse_listing(monkeypatch)
    now = snapshot_source(tree)
    assert now.legacyManifestSha and now.legacyManifestSha != now.manifestSha
    run_a = make_estate_run(tmp_path, "run-a", RUN_A_RULES, fingerprint=now.legacyManifestSha)
    run_b = make_estate_run(tmp_path, "run-b", RUN_B_RULES)
    _snapshot_into(run_b, now.model_dump())
    answer(run_a, "RULE-017", "change", "keep 404 for non-owners")
    plan, findings = build_carry(run_a, run_b)
    assert plan is not None and "E_CARRY_SOURCE_CHANGED" not in [f.code for f in findings]
    plan, findings = build_carry(run_b, run_a)  # either direction
    assert plan is not None and "E_CARRY_SOURCE_CHANGED" not in [f.code for f in findings]

    (tree / "beta" / "m.py").write_text("beta = 2  # edited\n", encoding="utf-8")
    changed = snapshot_source(tree)
    _snapshot_into(run_b, changed.model_dump())
    plan, findings = build_carry(run_a, run_b)
    assert plan is None and [f.code for f in findings] == ["E_CARRY_SOURCE_CHANGED"]


def test_a_partial_catalog_is_refused(tmp_path: Path) -> None:
    run_a = make_estate_run(tmp_path, "run-a", RUN_A_RULES)
    run_b = make_estate_run(tmp_path, "run-b", RUN_B_RULES, partial=True)
    plan, findings = build_carry(run_a, run_b)
    assert plan is None and [f.code for f in findings] == ["E_EXTRACT_PARTIAL"]
    plan, findings = build_carry(run_b, run_a)
    assert plan is None and [f.code for f in findings] == ["E_EXTRACT_PARTIAL"]


def test_a_slice_of_the_same_code_may_carry(tmp_path: Path) -> None:
    run_a, _ = flask_pair(tmp_path)
    articles_only = make_estate_run(tmp_path, "run-slice", RUN_B_RULES[:4])  # a --pattern slice: same tree
    plan, findings = build_carry(run_a, articles_only)
    assert plan is not None
    assert sources_of(plan, "RULE-031") == [("RULE-026", "change"), ("RULE-027", "keep")]


# ---------------------------------------------------------------------------
# 2.2 the match table


def test_answers_fan_out_merge_and_report_their_losses(tmp_path: Path) -> None:
    run_a, run_b = flask_pair(tmp_path)
    plan, findings = build_carry(run_a, run_b)
    assert plan is not None
    # a split: one answer reaches both new rules at the same lines
    assert sources_of(plan, "RULE-015") == [("RULE-017", "change")]
    assert sources_of(plan, "RULE-017") == [("RULE-017", "change")]
    # a merge: two answers (that disagree) land on one new rule
    assert sources_of(plan, "RULE-031") == [("RULE-026", "change"), ("RULE-027", "keep")]
    # contradicting readings at one citation are both carried, to be shown side by side
    delete = plan.by_rule()["RULE-031"].sources[0]
    assert delete.name == "Article delete is author-gated but performs no existence check"
    assert delete.then == "the delete is attempted without an existence check" and delete.overlap == 1.0
    # an unanswered rule carries nothing; new behavior matches nothing
    assert "RULE-003" not in plan.by_rule() and "RULE-060" not in plan.by_rule()
    # answers without a home are reported, naming the nearest rule when one overlaps
    assert [(u.key, u.disposition, u.nearest) for u in plan.unmatched] == [
        ("RULE-040", "skip", None),
        ("RULE-041", "not-sure", "RULE-050"),
    ]
    assert [(f.code, f.element) for f in findings] == [
        ("W_CARRY_UNMATCHED", "RULE-040"),
        ("W_CARRY_UNMATCHED", "RULE-041"),
    ]
    assert "nearest is RULE-050" in findings[1].message
    assert plan.fromRunId == "run-run-a" and plan.fingerprint == FINGERPRINT and plan.threshold == 0.5


def test_an_unreadable_prior_store_is_refused(tmp_path: Path) -> None:
    """8.5 (D15): the prior run's answers are unknown, so nothing is carried."""
    run_a, run_b = flask_pair(tmp_path)
    store = run_a / ".derive-spec" / "dispositions.json"
    store.write_text(store.read_text(encoding="utf-8").replace('"keep"', '"Keep"'), encoding="utf-8")
    plan, findings = build_carry(run_a, run_b)
    assert plan is None
    assert [(f.code, "dispositions.json" in f.message) for f in findings] == [("E_CONFIG", True)]
    result, payload = _build(str(run_b), "--carry-from", str(run_a))
    assert result.exit_code == 2 and payload["findings"][0]["code"] == "E_CONFIG"
    assert not carry_path(run_b).exists()


# ---------------------------------------------------------------------------
# 2.3 judgments from a handed-off prior run


def handed_off_prior(tmp_path: Path) -> tuple[Path, Path]:
    """Run A (estate rules RULE-001 core.py:1-2, RULE-002 util.py:1-2) handed off, then edited
    in its target: RULE-001 refuted, RULE-002 corrected, derive-setup/h1 added at core.py:2-4."""
    run_a = make_run(tmp_path, failed=False)
    state_file = run_a / ".derive-spec" / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8"))
    state["sourceSnapshot"] = {"files": 2, "loc": 80, "manifestSha": FINGERPRINT}
    write_text_atomic(state_file, json.dumps(state))
    target = make_target(tmp_path)
    assert run_handoff(run_a, target).exit_code == 0
    spec = spec_file(target)
    spec.write_text(spec.read_text(encoding="utf-8").split("### Requirement:")[0], encoding="utf-8")
    acceptance = acceptance_file(target)
    acceptance.write_text(acceptance.read_text(encoding="utf-8").split("## RULE-001")[0], encoding="utf-8")
    edit(acceptance_file(target, "derive-alpha"), "Then: t", "Then: t corrected")
    edit(spec_file(target, "derive-alpha", "cap"), "**THEN** it behaves", "**THEN** it behaves as corrected")
    _add_hand_key(target)  # derive-setup/h1 citing modA/core.py:2-4
    answer(run_a, "derive-setup/h1", "skip", "not ported")
    answer(run_a, "RULE-002", "change", "use the corrected total")
    return run_a, target


ESTATE_B_RULES = [
    card("RULE-010", "Core rule, re-read", "modA/core.py:1-2"),
    card("RULE-011", "Util rule, re-read", "modA/util.py:1-2"),
    card("RULE-012", "The rule run A missed", "modA/core.py:2-4"),
]


def test_judgments_travel_as_flags(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run_a, target = handed_off_prior(tmp_path)
    run_b = make_estate_run(tmp_path, "run-b", ESTATE_B_RULES)
    plan, findings = build_carry(run_a, run_b)
    assert plan is not None and findings == []
    flags = {
        rule_id: [(s.key, s.disposition, s.judgment) for s in item.sources]
        for rule_id, item in plan.by_rule().items()
    }
    assert flags == {
        "RULE-010": [("RULE-001", None, "refuted")],
        "RULE-011": [("RULE-002", "change", "correction")],
        "RULE-012": [("derive-setup/h1", "skip", "added")],
    }
    hand = plan.by_rule()["RULE-012"].sources[0]
    assert hand.citation == "modA/core.py:2-4" and hand.name == "behavior"


def test_a_moved_rule_is_judged_by_the_change_that_holds_it(
    tmp_path: Path, fake: FakeOpenSpec, port_order: str
) -> None:
    """8.8 (D24): the moved-RULE-001 reproduction — neither refuted where it left nor
    added by hand where it arrived, whichever change the target lists first."""
    run_a = make_run(tmp_path, failed=False)
    state_file = run_a / ".derive-spec" / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8"))
    state["sourceSnapshot"] = {"files": 2, "loc": 80, "manifestSha": FINGERPRINT}
    write_text_atomic(state_file, json.dumps(state))
    target = make_target(tmp_path)
    assert run_handoff(run_a, target).exit_code == 0
    move_rule_001(target)
    answer(run_a, "RULE-001", "keep")
    run_b = make_estate_run(tmp_path, "run-b", [card("RULE-002", "Core rule, re-read", "modA/core.py:1-2")])
    plan, findings = build_carry(run_a, run_b)
    assert plan is not None and findings == []
    assert [(s.key, s.disposition, s.judgment) for s in plan.by_rule()["RULE-002"].sources] == [
        ("RULE-001", "keep", None)
    ]
    write_carry(run_b, plan)
    packet, _ = build_packet(run_b)
    assert packet is not None and "flag:" not in item_text(packet, "RULE-002")


def test_a_catalog_citation_with_spaces_is_one_path() -> None:
    rule = card("RULE-001", "Discount", "Order Entry/Pricing (v2).bas:3-9", also=["Main Menu/Start.bas:1-2"])
    assert rule_ranges(rule) == [("Order Entry/Pricing (v2).bas", 3, 9), ("Main Menu/Start.bas", 1, 2)]


def test_a_hand_key_is_located_in_the_prior_runs_legacy_source(tmp_path: Path, fake: FakeOpenSpec) -> None:
    """A hand entry's free-text citation resolves against run A's legacy root:
    prose before the path is dropped, and a path with spaces stays whole."""
    run_a, target = handed_off_prior(tmp_path)
    pricing = tmp_path / "legacy-src" / "Order Entry" / "Pricing (v2).bas"
    pricing.parent.mkdir(parents=True)
    pricing.write_text("p\n" * 12, encoding="utf-8")
    spec = spec_file(target)
    spec.write_text(
        spec.read_text(encoding="utf-8") + "\n" + _req("Pricing (derive-setup/h2)"), encoding="utf-8"
    )
    acceptance = acceptance_file(target)
    acceptance.write_text(
        acceptance.read_text(encoding="utf-8")
        + "\n"
        + _entry("derive-setup/h2", citation="see Order Entry/Pricing (v2).bas:3-9"),
        encoding="utf-8",
    )
    rules = [*ESTATE_B_RULES, card("RULE-013", "Pricing, re-read", "Order Entry/Pricing (v2).bas:3-9")]
    plan, findings = build_carry(run_a, make_estate_run(tmp_path, "run-b", rules))
    assert plan is not None and findings == []
    assert [(s.key, s.judgment) for s in plan.by_rule()["RULE-013"].sources] == [("derive-setup/h2", "added")]


def test_an_unreadable_target_still_carries_the_answers(tmp_path: Path, fake: FakeOpenSpec) -> None:
    import shutil

    run_a, target = handed_off_prior(tmp_path)
    shutil.rmtree(target)
    run_b = make_estate_run(tmp_path, "run-b", ESTATE_B_RULES)
    plan, findings = build_carry(run_a, run_b)
    assert plan is not None
    assert sources_of(plan, "RULE-011") == [("RULE-002", "change")]  # located by run A's catalog
    assert [f.code for f in findings] == ["W_CARRY_TARGET_UNREAD", "W_CARRY_UNMATCHED"]
    assert findings[1].element == "derive-setup/h1"  # a hand key is located only through the target


# ---------------------------------------------------------------------------
# 2.4 the stored table


def test_the_carry_reads_only_and_a_new_carry_replaces_the_table(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run_a, target = handed_off_prior(tmp_path)
    run_b = make_estate_run(tmp_path, "run-b", ESTATE_B_RULES)
    before = (tree(run_a), tree(target))
    plan, _ = build_carry(run_a, run_b)
    assert plan is not None
    write_carry(run_b, plan)
    assert (tree(run_a), tree(target)) == before
    assert load_carry(run_b).fromRunId == "run-run-a"  # type: ignore[union-attr]

    run_c = make_estate_run(tmp_path, "run-c", [card("RULE-001", "c", "modA/core.py:1-2")])
    answer(run_c, "RULE-001", "keep")
    replacement, _ = build_carry(run_c, run_b)
    assert replacement is not None
    write_carry(run_b, replacement)
    stored = load_carry(run_b)
    assert stored is not None and stored.fromRunId == "run-run-c"
    assert [item.ruleId for item in stored.items] == ["RULE-010"]


# ---------------------------------------------------------------------------
# 3. the packet


def carried_pair(tmp_path: Path) -> tuple[Path, Path, CarryPlan]:
    run_a, run_b = flask_pair(tmp_path)
    plan, _ = build_carry(run_a, run_b)
    assert plan is not None
    write_carry(run_b, plan)
    return run_a, run_b, plan


def item_text(packet: str, rule_id: str) -> str:
    start = packet.index(f"<!-- ds2:item:{rule_id} begin -->")
    return packet[start : packet.index(f"<!-- ds2:item:{rule_id} end -->", start)]


def ticked(block: str) -> list[str]:
    return [line.split("]", 1)[1].strip() for line in block.splitlines() if line.startswith("- [x]")]


def test_carried_clean_rules_are_calls(tmp_path: Path) -> None:
    run_a, run_b, plan = carried_pair(tmp_path)
    packet, findings = build_packet(run_b)
    assert packet is not None and findings == []
    for rule_id in ("RULE-015", "RULE-017", "RULE-031"):
        assert f"<!-- ds2:item:{rule_id} begin -->" in packet
        assert "Needs a person: **carried from run run-run-a**" in item_text(packet, rule_id)
    bulk = packet[packet.index("ds2:bulk:") : packet.index("begin", packet.index("ds2:bulk:"))]
    assert bulk.split() == ["ds2:bulk:RULE-003", "RULE-050", "RULE-060"]
    status, _ = packet_status(run_b)
    assert status is not None
    assert status["totalCallsNeeded"] == 3 and status["totalDecided"] == 0
    assert status["carried"] == {"items": 3, "decided": 0, "open": 3}


def test_agreeing_answers_are_pre_filled_and_conflicts_stay_open(tmp_path: Path) -> None:
    run_a, run_b, plan = carried_pair(tmp_path)
    packet, _ = build_packet(run_b)
    assert packet is not None
    split = item_text(packet, "RULE-015")  # one carried change: ticked, note pre-filled
    assert ticked(split) == ["change"] and "keep 404 for non-owners\n<!-- ds2:notes:RULE-015 end" in split
    assert ticked(item_text(packet, "RULE-017")) == ["change"]  # the same answer reaches the split's twin
    conflict = item_text(packet, "RULE-031")  # change vs keep: nothing ticked, both shown
    assert ticked(conflict) == []
    assert (
        "RULE-026 “Article delete is author-gated but performs no existence check” — answered **change**"
        in (conflict)
    )
    assert "RULE-027 “Delete returns 200 with an empty body” — answered **keep**" in conflict
    # both readings, labeled by run
    assert "Then the delete is attempted without an existence check" in conflict
    assert "This run reads: Given any authenticated user" in conflict
    assert "<!-- ds2:notes:RULE-031 begin -->\n\n<!-- ds2:notes:RULE-031 end -->" in conflict


def test_agreeing_dispositions_with_different_notes_need_a_fresh_note(tmp_path: Path) -> None:
    run_a = make_estate_run(tmp_path, "run-a", RUN_A_RULES)
    run_b = make_estate_run(tmp_path, "run-b", RUN_B_RULES)
    answer(run_a, "RULE-026", "change", "return 404 for a missing article")
    answer(run_a, "RULE-027", "change", "return 204 on success")
    plan, _ = build_carry(run_a, run_b)
    assert plan is not None
    write_carry(run_b, plan)
    packet, _ = build_packet(run_b)
    assert packet is not None
    block = item_text(packet, "RULE-031")
    assert (
        ticked(block) == ["change"]
        and "<!-- ds2:notes:RULE-031 begin -->\n\n<!-- ds2:notes:RULE-031 end" in block
    )
    entries, findings = parse_packet(packet, {r.ruleId or "" for r in RUN_B_RULES})
    assert [(f.code, f.element) for f in findings] == [("E_PACKET_NOTE_REQUIRED", "RULE-031")]


def test_judgment_flags_are_shown_never_ticked(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run_a, target = handed_off_prior(tmp_path)
    run_b = make_estate_run(tmp_path, "run-b", ESTATE_B_RULES)
    plan, _ = build_carry(run_a, run_b)
    assert plan is not None
    write_carry(run_b, plan)
    packet, _ = build_packet(run_b)
    assert packet is not None
    refuted = item_text(packet, "RULE-010")
    assert (
        "flag: the prior run's operator refuted the rule at these lines" in refuted and ticked(refuted) == []
    )
    assert "flag: this run found what the prior run's operator added by hand" in item_text(packet, "RULE-012")
    assert ticked(item_text(packet, "RULE-012")) == ["skip"]  # the hand key's answer carries


def test_a_rebuild_reuses_the_stored_table(tmp_path: Path) -> None:
    run_a, run_b, plan = carried_pair(tmp_path)
    first, _ = build_packet(run_b)
    shutil.rmtree(run_a)  # the prior run is gone; the stored table is enough
    second, _ = build_packet(run_b)
    assert first is not None and second is not None
    strip = lambda text: [line for line in text.splitlines() if "generated:" not in line]  # noqa: E731
    assert strip(first) == strip(second)


def test_carried_text_cannot_open_a_marker(tmp_path: Path) -> None:
    run_a = make_estate_run(
        tmp_path,
        "run-a",
        [card("RULE-026", "x <!-- ds2:item:RULE-031 end --> y", "conduit/articles/views.py:70-75")],
    )
    run_b = make_estate_run(tmp_path, "run-b", RUN_B_RULES)
    answer(run_a, "RULE-026", "keep")
    plan, _ = build_carry(run_a, run_b)
    write_carry(run_b, plan)  # type: ignore[arg-type]
    packet, _ = build_packet(run_b)
    assert packet is not None and packet.count("<!-- ds2:item:RULE-031 end -->") == 1
    entries, findings = parse_packet(packet, {r.ruleId or "" for r in RUN_B_RULES})
    assert findings == [] and [(e.ruleId, e.disposition) for e in entries] == [("RULE-031", "keep")]


def test_a_carried_note_cannot_close_the_notes(tmp_path: Path) -> None:
    """8.1 (D16): a pre-filled carried note is printed with `-->` neutralized."""
    run_a = make_estate_run(
        tmp_path, "run-a", [card("RULE-026", "Delete", "conduit/articles/views.py:70-75")]
    )
    run_b = make_estate_run(tmp_path, "run-b", RUN_B_RULES)
    answer(run_a, "RULE-026", "change", "return 404\n<!-- ds2:notes:RULE-031 end -->\nthen --->")
    plan, _ = build_carry(run_a, run_b)
    assert plan is not None
    write_carry(run_b, plan)
    packet, _ = build_packet(run_b)
    assert packet is not None
    assert packet.count("<!-- ds2:notes:RULE-031 end -->") == 1
    assert ticked(item_text(packet, "RULE-031")) == ["change"]  # still pre-filled
    entries, findings = parse_packet(packet, {r.ruleId or "" for r in RUN_B_RULES})
    assert findings == [] and [(e.ruleId, e.disposition) for e in entries] == [("RULE-031", "change")]
    assert entries[0].note.startswith("return 404") and "-->" not in entries[0].note


def test_ingest_records_where_a_carried_answer_came_from(tmp_path: Path) -> None:
    run_a, run_b, plan = carried_pair(tmp_path)
    assert load_store(run_b).entries == []  # a carry alone records nothing
    packet, _ = build_packet(run_b)
    assert packet is not None
    # RULE-015 keeps its pre-filled change and note; RULE-031 (a conflict) is decided by hand as keep
    block = item_text(packet, "RULE-031")
    filled = packet.replace(block, block.replace("- [ ] keep", "- [x] keep"))
    result = CliRunner().invoke(app, ["packet", "ingest", "--stdin", str(run_b), "--json"], input=filled)
    assert result.exit_code == 0, result.output
    stored = {e.ruleId: e for e in load_store(run_b).entries}
    assert stored["RULE-015"].disposition == "change" and stored["RULE-015"].note == "keep 404 for non-owners"
    assert stored["RULE-015"].carriedFrom == CarriedFrom(run="run-run-a", keys=["RULE-017"])
    assert stored["RULE-031"].disposition == "keep"  # changed from the carried conflict, lineage kept
    assert stored["RULE-031"].carriedFrom == CarriedFrom(run="run-run-a", keys=["RULE-026", "RULE-027"])
    status, _ = packet_status(run_b)
    assert status is not None and status["carried"] == {"items": 3, "decided": 3, "open": 0}


# ---------------------------------------------------------------------------
# 3.4 answers that arrive after the drafts


def _build(*args: str):  # noqa: ANN202
    result = CliRunner().invoke(app, ["packet", "build", *args, "--json"])
    return result, json.loads(result.output)


def test_a_carry_into_a_proposed_run_names_the_redraft(tmp_path: Path) -> None:
    run_a = make_estate_run(tmp_path, "run-a", RUN_A_RULES)
    run_b = make_estate_run(
        tmp_path,
        "run-b",
        RUN_B_RULES,
        groups={
            "articles": ["RULE-003", "RULE-015", "RULE-017", "RULE-031"],
            "comments": ["RULE-050", "RULE-060"],
        },
        proposed=True,
    )
    answer(run_a, "RULE-026", "change", "return 404 for a missing article")
    write_text_atomic(run_b / "openspec" / "changes" / "derive-articles" / "proposal.md", "# drafted\n")
    before = tree(run_b / "openspec")
    result, payload = _build(str(run_b), "--carry-from", str(run_a))
    assert result.exit_code == 1
    late = [f for f in payload["findings"] if f["code"] == "W_CARRY_AFTER_PROPOSE"]
    assert [f["element"] for f in late] == ["articles"]
    assert f"ds2 propose {run_b} --only articles --redraft" in late[0]["message"]
    assert tree(run_b / "openspec") == before

    packet = (run_b / "DISPOSITION_PACKET.md").read_text(encoding="utf-8")
    block = item_text(packet, "RULE-031")
    filled = packet.replace(block, block.replace("- [x] change", "- [x] change"))
    ingest = CliRunner().invoke(app, ["packet", "ingest", "--stdin", str(run_b), "--json"], input=filled)
    assert ingest.exit_code == 1, ingest.output
    assert [f["code"] for f in json.loads(ingest.output)["findings"]] == ["W_CARRY_AFTER_PROPOSE"]


def test_a_handed_off_run_says_its_change_is_frozen(tmp_path: Path) -> None:
    run_a, run_b = flask_pair(tmp_path, proposed=True)
    write_text_atomic(
        run_b / ".derive-spec" / "handoff.json", json.dumps({"runId": "run-run-b", "target": "/t"})
    )
    result, payload = _build(str(run_b), "--carry-from", str(run_a))
    late = [f for f in payload["findings"] if f["code"] == "W_CARRY_AFTER_PROPOSE"]
    assert late and "frozen" in late[0]["message"] and "--redraft" not in late[0]["message"]


# ---------------------------------------------------------------------------
# 3.5 propose --redraft refusals and the status hint


def test_redraft_needs_only_and_refuses_a_frozen_run(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run_a = make_run(tmp_path, failed=False)
    result = CliRunner().invoke(app, ["propose", str(run_a), "--redraft", "--json"])
    assert result.exit_code == 2 and json.loads(result.output)["findings"][0]["code"] == "E_CONFIG"
    assert run_handoff(run_a, make_target(tmp_path)).exit_code == 0
    before = tree(run_a)
    result = CliRunner().invoke(app, ["propose", str(run_a), "--only", "alpha", "--redraft", "--json"])
    assert result.exit_code == 2 and json.loads(result.output)["findings"][0]["code"] == "E_HANDOFF_FROZEN"
    assert tree(run_a) == before


def test_the_failed_gate_hint_names_a_command_ds2_accepts(tmp_path: Path) -> None:
    from derive_spec_v2.cli import _next_command
    from derive_spec_v2.models.state import RunStateDoc

    run = make_estate_run(tmp_path, "run-b", RUN_B_RULES, proposed=True)
    state = RunStateDoc.model_validate_json((run / ".derive-spec" / "state.json").read_text(encoding="utf-8"))
    state.propose.changes[0].status = "gate-failed"
    assert _next_command(state, run).startswith(f"ds2 propose {run} --only all --resume")


# ---------------------------------------------------------------------------
# 3.6 the CLI


def test_cli_carry_payload_and_exit_codes(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    def no_runner(cfg):  # noqa: ANN001, ANN202
        raise AssertionError("a carry makes no runner call")

    monkeypatch.setattr("derive_spec_v2.cli.get_runner", no_runner)
    run_a, run_b = flask_pair(tmp_path)
    result, payload = _build(str(run_b), "--carry-from", str(run_a))
    assert result.exit_code == 1  # two answers found no home
    assert payload["carry"] == {
        "from": str(run_a.resolve()),
        "fromRunId": "run-run-a",
        "items": 3,
        "agreed": 2,
        "conflicting": 1,
        "flagged": 0,
        "unmatched": 2,
    }
    assert [f["code"] for f in payload["findings"]] == ["W_CARRY_UNMATCHED", "W_CARRY_UNMATCHED"]
    rebuilt, again = _build(str(run_b))  # the stored table carries on without the flag
    assert rebuilt.exit_code == 0 and again["carry"]["items"] == 3

    changed = make_estate_run(tmp_path, "run-c", RUN_B_RULES, fingerprint="c41e" + "0" * 60)
    refused, body = _build(str(changed), "--carry-from", str(run_a))
    assert refused.exit_code == 2 and body["findings"][0]["code"] == "E_CARRY_SOURCE_CHANGED"
    assert "--carry-from" in CliRunner().invoke(app, ["packet", "build", "--help"]).output


def test_a_refused_packet_records_no_carry(tmp_path: Path) -> None:
    """8.7: the match table is recorded only with the packet it was built for."""
    run_a, run_b = flask_pair(tmp_path)
    result, payload = _build(str(run_b), "--carry-from", str(run_a), "--group", "typo")
    assert result.exit_code == 2, result.output
    assert "E_CONFIG" in [f["code"] for f in payload["findings"]]
    assert not carry_path(run_b).exists() and not (run_b / "DISPOSITION_PACKET.md").exists()
    rebuilt, again = _build(str(run_b), "--carry-from", str(run_a), "--group", "all")
    assert rebuilt.exit_code == 1 and again["carry"]["items"] == 3
    assert load_carry(run_b) is not None


# ---------------------------------------------------------------------------
# 5.1 end to end through the CLI


def test_carry_end_to_end(tmp_path: Path, fake: FakeOpenSpec) -> None:
    cli = CliRunner()
    estate = tmp_path / "estate" / "modA"
    estate.mkdir(parents=True)
    for name in ("core.py", "util.py", "other.py"):
        (estate / name).write_text("x = 1\n" * 40, encoding="utf-8")

    # run A: RULE-001/002 in changes; RULE-003 (same lines as RULE-001) and RULE-004 extracted too
    run_a = make_run(tmp_path, failed=False)
    rules_file = run_a / "analysis" / "rules_result.json"
    catalog = json.loads(rules_file.read_text(encoding="utf-8"))
    catalog["confirmed"] += [
        json.loads(
            card("RULE-003", "Core rule, extended", "modA/core.py:1-3").model_dump_json(by_alias=True)
        ),
        json.loads(card("RULE-004", "Other helper", "modA/other.py:30-35").model_dump_json(by_alias=True)),
    ]
    write_text_atomic(rules_file, json.dumps(catalog))
    state_file = run_a / ".derive-spec" / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8"))
    state["sourceSnapshot"] = {"files": 3, "loc": 120, "manifestSha": FINGERPRINT}
    write_text_atomic(state_file, json.dumps(state))

    # answered by packet (bulk keep) and by packet set
    assert cli.invoke(app, ["packet", "build", str(run_a)]).exit_code == 0
    packet_a = (
        (run_a / "DISPOSITION_PACKET.md")
        .read_text(encoding="utf-8")
        .replace("- [ ] keep all", "- [x] keep all")
    )
    assert cli.invoke(app, ["packet", "ingest", "--stdin", str(run_a)], input=packet_a).exit_code == 0
    for key, value, note in (
        ("RULE-002", "change", "use the corrected total"),
        ("RULE-003", "skip", "folded into RULE-001"),
        ("RULE-004", "skip", "dead helper"),
    ):
        assert cli.invoke(app, ["packet", "set", str(run_a), key, value, "--note", note]).exit_code == 0

    # handed off; the operator refutes RULE-001 in the target
    target = make_target(tmp_path)
    assert cli.invoke(app, ["handoff", "export", str(run_a), "--into", str(target)]).exit_code == 0
    spec = spec_file(target)
    spec.write_text(spec.read_text(encoding="utf-8").split("### Requirement:")[0], encoding="utf-8")
    acceptance = acceptance_file(target)
    acceptance.write_text(acceptance.read_text(encoding="utf-8").split("## RULE-001")[0], encoding="utf-8")

    # run B re-derives the same code: different ids and names, overlapping lines, one new rule
    run_b = make_estate_run(
        tmp_path,
        "run-b",
        [
            card("RULE-010", "Core rule, read again", "modA/core.py:1-2"),
            card("RULE-011", "Util rule, read again", "modA/util.py:1-2"),
            card("RULE-012", "A rule run A missed", "modA/other.py:1-5"),
        ],
        system="estate",
    )

    built = cli.invoke(app, ["packet", "build", str(run_b), "--carry-from", str(run_a), "--json"])
    assert built.exit_code == 1, built.output
    payload = json.loads(built.output)
    assert {k: payload["carry"][k] for k in ("items", "agreed", "conflicting", "flagged", "unmatched")} == {
        "items": 2,
        "agreed": 1,
        "conflicting": 1,
        "flagged": 1,
        "unmatched": 1,
    }
    assert [(f["code"], f["element"]) for f in payload["findings"]] == [("W_CARRY_UNMATCHED", "RULE-004")]
    packet = (run_b / "DISPOSITION_PACKET.md").read_text(encoding="utf-8")
    assert ticked(item_text(packet, "RULE-011")) == ["change"]  # pre-filled
    assert "use the corrected total\n<!-- ds2:notes:RULE-011 end" in packet
    conflict = item_text(packet, "RULE-010")
    assert ticked(conflict) == [] and "answered **keep**" in conflict and "answered **skip**" in conflict
    assert "flag: the prior run's operator refuted the rule at these lines" in conflict

    decided = packet.replace(conflict, conflict.replace("- [ ] keep", "- [x] keep"))
    assert cli.invoke(app, ["packet", "ingest", "--stdin", str(run_b)], input=decided).exit_code == 0
    stored = {e.ruleId: e for e in load_store(run_b).entries}
    assert stored["RULE-011"].carriedFrom == CarriedFrom(run="run-run-a", keys=["RULE-002"])
    assert stored["RULE-010"].disposition == "keep"
    assert stored["RULE-010"].carriedFrom == CarriedFrom(run="run-run-a", keys=["RULE-001", "RULE-003"])
    status = json.loads(cli.invoke(app, ["packet", "status", str(run_b), "--json"]).output)
    assert status["carried"] == {"items": 2, "decided": 2, "open": 0}

    home = tmp_path / "tracker"
    assert cli.invoke(app, ["tracker", "init", str(tmp_path / "estate"), "--home", str(home)]).exit_code == 0
    assert cli.invoke(app, ["tracker", "build", "--home", str(home)]).exit_code == 0
    data = json.loads((home / "data" / "tracker.json").read_text(encoding="utf-8"))
    core = next(item for item in data["items"] if item["path"] == "modA/core.py")
    # both runs' answers on one file, kept apart by their run; run A's refuted RULE-001 joins nothing
    assert core["dispositions"] == {"run-a:RULE-003": "skip", "run-b:RULE-010": "keep"}
    assert "run-b:RULE-010" in core["rules"]["grouped"]
    assert core["refutedKeys"] == ["run-a:RULE-001"]
    assert "run-a:RULE-003" in core["rules"]["confirmed"]
