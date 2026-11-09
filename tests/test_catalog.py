"""Catalog semantics: dedupe, verdicts, consolidation, P0 panel, ids."""

from __future__ import annotations

import pytest
from conftest import sample_card
from pydantic import ValidationError

from derive_spec_v2.extract.catalog import Catalog, renderer_sort_key
from derive_spec_v2.models.rules import (
    ComplianceVerdict,
    ConsolidateGroup,
    P0Judgement,
    RefereeVerdict,
)


def test_dedupe_is_source_file_plus_normalized_name() -> None:
    catalog = Catalog("shop", "modules")
    rule = sample_card("Order total includes tax", source="src/pricing.py:10-22")
    fresh1 = catalog.absorb([rule])
    dup = sample_card("order   TOTAL includes TAX", source="src/pricing.py:30-40")
    fresh2 = catalog.absorb([dup])
    assert len(fresh1) == 1 and fresh2 == []


def test_dedupe_keys_differ_by_file() -> None:
    catalog = Catalog("shop", "modules")
    assert catalog.absorb([sample_card("Same name", source="src/a.py:1-2")])
    assert catalog.absorb([sample_card("Same name", source="src/b.py:1-2")])  # different file: new


def test_dedupe_file_is_everything_before_the_last_range() -> None:
    catalog = Catalog("shop", "modules")
    assert catalog.dedupe_key(sample_card("R", source="Order Entry/Pricing (v2).bas:3-9"))[0] == (
        "Order Entry/Pricing (v2).bas"
    )
    # two files whose names share the part before a colon are two files
    assert catalog.absorb([sample_card("Same name", source="Lib:A.bas:1-2")])
    assert catalog.absorb([sample_card("Same name", source="Lib:B.bas:1-2")])


def test_wrong_citation_corrected_to_a_path_with_spaces() -> None:
    catalog = Catalog("shop", "modules")
    rule = sample_card("Discount", source="Main.bas:1-2")
    fresh = catalog.absorb([rule])
    catalog.fold_verdicts(
        fresh,
        [
            RefereeVerdict(
                ruleRef="Main.bas:1-2 | Discount",
                verdict="wrong-citation",
                reason="the discount is computed in the pricing module",
                correctedSource="Order Entry/Pricing (v2).bas:3-9",
            )
        ],
    )
    assert [r.source for r in catalog.confirmed] == ["Order Entry/Pricing (v2).bas:3-9"]


def test_refuted_key_never_resurfaces() -> None:
    catalog = Catalog("shop", "modules")
    rule = sample_card("Guard", source="src/guard.py:1-5")
    fresh = catalog.absorb([rule])
    catalog.fold_verdicts(
        fresh, [RefereeVerdict(ruleRef="src/guard.py:1-5 | Guard", verdict="refuted", reason="comment only")]
    )
    assert catalog.confirmed == [] and len(catalog.rejected) == 1
    # the same rule mined again by a later extractor is not fresh — dedupe
    # happens before verification, so a refuted key cannot come back
    assert catalog.absorb([rule.model_copy()]) == []


def test_verdict_confirmed() -> None:
    catalog = Catalog("shop", "modules")
    rule = sample_card("Tax rate", source="src/tax.py:3-9")
    fresh = catalog.absorb([rule])
    catalog.fold_verdicts(
        fresh,
        [RefereeVerdict(ruleRef="src/tax.py:3-9 | Tax rate", verdict="confirmed", reason="lines compute it")],
    )
    assert [r.name for r in catalog.confirmed] == ["Tax rate"]


def test_verdict_wrong_citation_recites_at_medium() -> None:
    catalog = Catalog("shop", "modules")
    rule = sample_card("Tax rate", source="src/tax.py:3-9")
    fresh = catalog.absorb([rule])
    catalog.fold_verdicts(
        fresh,
        [
            RefereeVerdict(
                ruleRef="src/tax.py:3-9 | Tax rate",
                verdict="wrong-citation",
                reason="cited lines are imports",
                correctedSource="src/tax.py:40-52",
            )
        ],
    )
    assert len(catalog.confirmed) == 1
    updated = catalog.confirmed[0]
    assert updated.source == "src/tax.py:40-52"
    assert updated.confidence == "Medium"
    assert updated.smeQuestion


def test_verdict_wrong_citation_at_seen_location_folds() -> None:
    catalog = Catalog("shop", "modules")
    # the same behavior sighted in two files: one confirmed, one corrected onto
    # the first's location — the correction is a duplicate sighting
    first = sample_card("Tax rate", source="src/tax.py:40-52")
    second = sample_card("Tax rate", source="src/other.py:3-9")
    fresh = catalog.absorb([first, second])
    catalog.fold_verdicts(
        fresh,
        [
            RefereeVerdict(ruleRef="src/tax.py:40-52 | Tax rate", verdict="confirmed", reason="ok"),
            RefereeVerdict(
                ruleRef="src/other.py:3-9 | Tax rate",
                verdict="wrong-citation",
                reason="wrong lines",
                correctedSource="src/tax.py:40-52",  # the first rule's location
            ),
        ],
    )
    assert len(catalog.confirmed) == 1
    assert len(catalog.folded) == 1
    assert catalog.folded[0].into == "Tax rate"


def test_missing_verdict_marks_unverified() -> None:
    catalog = Catalog("shop", "modules")
    rule = sample_card("Odd rule", source="src/x.py:1-2")
    fresh = catalog.absorb([rule])
    catalog.fold_verdicts(fresh, [])
    assert catalog.confirmed == [] and len(catalog.unverified) == 1


def test_consolidation_absorbs_duplicates() -> None:
    catalog = Catalog("shop", "modules")
    keep = sample_card("Order total", source="src/a.py:1-10", priority="P1")
    dup = sample_card(
        "Order total",
        source="src/b.py:1-10",
        priority="P0",
        confidence="Medium",
        smeQuestion="Which formula?",
        suspectedDefect="rounds down wrongly",
    )
    chunk = [keep, dup]
    folded = catalog.apply_consolidation(chunk, [ConsolidateGroup(keep=1, merge=[2])])
    assert folded == 1
    assert keep.source == "src/a.py:1-10"
    assert keep.alsoCited == ["src/b.py:1-10"]
    assert keep.priority == "P0"  # highest priority wins
    assert keep.confidence == "Medium"  # lowest confidence wins
    assert keep.suspectedDefect and "rounds down wrongly" in keep.suspectedDefect
    assert keep.smeQuestion and "Which formula?" in keep.smeQuestion
    assert len(catalog.folded) == 1 and catalog.folded[0].into == "Order total"


def test_consolidation_removes_merged_rules_from_confirmed_by_identity() -> None:
    catalog = Catalog("shop", "modules")
    keep = sample_card("Order total", source="src/a.py:1-10")
    dup = sample_card("Order total again", source="src/b.py:1-10")
    twin = dup.model_copy()  # equal to the duplicate, but a different rule: it stays
    catalog.confirmed = [keep, dup, twin]
    folded = catalog.apply_consolidation([keep, dup], [ConsolidateGroup(keep=1, merge=[2])])
    assert folded == 1
    assert [id(rule) for rule in catalog.confirmed] == [id(keep), id(twin)]
    assert [(f.name, f.into) for f in catalog.folded] == [("Order total again", "Order total")]
    # ids and the final catalog never see the merged rule
    final = catalog.to_catalog()
    assert final.stats.confirmed == 2 and final.stats.folded == 1


def test_consolidation_rejects_out_of_range_groups() -> None:
    catalog = Catalog("shop", "modules")
    chunk = [sample_card("A", source="src/a.py:1-2"), sample_card("B", source="src/b.py:1-2")]
    folded = catalog.apply_consolidation(chunk, [ConsolidateGroup(keep=9, merge=[1])])
    assert folded == 0
    assert catalog.folded == []


def test_consolidation_rejects_overlapping_merges() -> None:
    catalog = Catalog("shop", "modules")
    chunk = [sample_card(f"R{i}", source=f"src/{i}.py:1-2") for i in range(4)]
    groups = [ConsolidateGroup(keep=1, merge=[2]), ConsolidateGroup(keep=3, merge=[2])]
    folded = catalog.apply_consolidation(chunk, groups)
    assert folded == 1  # second group re-merges an already-merged rule: skipped


def _comp(justified: bool, reason: str = "core") -> ComplianceVerdict:
    return ComplianceVerdict(ruleRef="src/pay.py:5-9 | Charge card", p0Justified=justified, reason=reason)


# trim-redundant-extraction-checks (D1–D3): the panel table, one test per row


def test_p0_panel_compliance_alone_demotes_and_keeps_confidence() -> None:
    catalog = Catalog("shop", "modules")
    rule = sample_card("Charge card", source="src/pay.py:5-9")
    catalog.apply_p0_panel(rule, _comp(False, "operational convenience"), None)
    assert rule.priority == "P1" and rule.confidence == "High"  # no fidelity read, confidence stands
    assert rule.smeQuestion and "operational convenience" in rule.smeQuestion
    assert rule.name not in catalog.coverage.p0Unjudged


def test_p0_panel_fidelity_demotes_a_compliance_survivor() -> None:
    catalog = Catalog("shop", "modules")
    rule = sample_card("Charge card", source="src/pay.py:5-9")
    catalog.apply_p0_panel(
        rule, _comp(True), P0Judgement(p0Justified=False, faithful=True, reason="convenience")
    )
    assert rule.priority == "P1" and rule.confidence == "High"
    assert rule.smeQuestion and "convenience" in rule.smeQuestion


def test_p0_panel_fidelity_drops_confidence() -> None:
    catalog = Catalog("shop", "modules")
    rule = sample_card("Charge card", source="src/pay.py:5-9")
    catalog.apply_p0_panel(
        rule, _comp(True), P0Judgement(p0Justified=True, faithful=False, reason="edge case differs")
    )
    assert rule.priority == "P0"  # justified stays P0
    assert rule.confidence == "Medium"
    assert rule.smeQuestion and "edge case differs" in rule.smeQuestion


def test_p0_panel_both_judges_keep_the_rule_whole() -> None:
    catalog = Catalog("shop", "modules")
    rule = sample_card("Charge card", source="src/pay.py:5-9")
    catalog.apply_p0_panel(rule, _comp(True), P0Judgement(p0Justified=True, faithful=True, reason="ok"))
    assert (rule.priority, rule.confidence, rule.smeQuestion) == ("P0", "High", None)


def test_p0_panel_missing_compliance_keeps_p0_flagged() -> None:
    catalog = Catalog("shop", "modules")
    rule = sample_card("Charge card", source="src/pay.py:5-9")
    catalog.apply_p0_panel(rule, None, None)
    assert rule.priority == "P0"  # never silently demoted
    assert rule.confidence == "Medium"
    assert rule.name in catalog.coverage.p0Unjudged


def test_p0_panel_missing_fidelity_after_a_justifying_compliance_keeps_p0_flagged() -> None:
    catalog = Catalog("shop", "modules")
    rule = sample_card("Charge card", source="src/pay.py:5-9")
    catalog.apply_p0_panel(rule, _comp(True), None)
    assert rule.priority == "P0" and rule.confidence == "Medium"
    assert rule.name in catalog.coverage.p0Unjudged


def test_p0_panel_compliance_fidelity_present_but_compliance_missing() -> None:
    # a fidelity verdict without a compliance one cannot happen in the pipeline; the table still
    # treats it as "compliance missing": keep P0, flag it
    catalog = Catalog("shop", "modules")
    rule = sample_card("Charge card", source="src/pay.py:5-9")
    catalog.apply_p0_panel(rule, None, P0Judgement(p0Justified=True, faithful=True, reason="ok"))
    assert rule.priority == "P0" and rule.name in catalog.coverage.p0Unjudged


def test_rule_ids_in_renderer_order() -> None:
    catalog = Catalog("shop", "modules")
    calc_p1 = sample_card("Calc B", category="Calculation", priority="P1", source="src/z.py:1-2")
    calc_p0 = sample_card("Calc A", category="Calculation", priority="P0", source="src/a.py:1-2")
    valid = sample_card("Valid A", category="Validation", priority="P0", source="src/b.py:1-2")
    catalog.confirmed = [calc_p1, calc_p0, valid]
    final = catalog.to_catalog()
    ids = [r.ruleId for r in final.confirmed]
    assert ids == ["RULE-001", "RULE-002", "RULE-003"]
    assert [r.name for r in final.confirmed] == ["Calc A", "Calc B", "Valid A"]
    assert final.stats.p0 == 2 and final.stats.confirmed == 3


def test_renderer_sort_key_unknown_category_last() -> None:
    with pytest.raises(ValidationError):
        sample_card(category="Vibes")
    rule = sample_card("Policy", category="Policy", priority="P2", source="src/p.py:1-2")
    assert renderer_sort_key(rule)[0] == 3  # after the four known categories
