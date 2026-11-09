"""Rule-card schema validation — the pipeline's data contract."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from derive_spec_v2.models.grouping import Grouping, GroupingsFile, PartitionCheck
from derive_spec_v2.models.rules import (
    CITATION_RANGE_RE,
    ExtractorResult,
    P0Judgement,
    RefereeBatch,
    RuleCard,
    RuleCatalog,
    citation_path,
    folded_still_confirmed,
)


def card(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "name": "Order total includes tax",
        "category": "Calculation",
        "priority": "P0",
        "source": "src/pricing.py:10-22",
        "plainEnglish": "The order total is the line sum plus tax.",
        "given": "an order with line items",
        "when": "the total is computed",
        "then": "the total equals the line sum plus tax",
        "confidence": "High",
    }
    base.update(overrides)
    return base


def test_valid_card_round_trip() -> None:
    c = RuleCard.model_validate(card())
    assert c.ruleId is None
    with_and = RuleCard.model_validate(card(**{"and": "tax rate is per region"}))
    assert with_and.and_ == "tax rate is per region"


def test_model_returning_arrays_coerces_to_text() -> None:
    """Live-observed with glm-5.2: parameters as a JSON array (and prose fields
    as lists) must join to text, not fail the card."""
    coerced = RuleCard.model_validate(card(parameters=["rate 8.25%", "cap 500.00"]))
    assert coerced.parameters == "rate 8.25%; cap 500.00"
    coerced2 = RuleCard.model_validate(card(**{"given": ["an order exists", "with line items"]}))
    assert coerced2.given == "an order exists; with line items"
    # an object flattens to key: value lines
    coerced3 = RuleCard.model_validate(card(parameters={"rate": "8.25%"}))
    assert coerced3.parameters == "rate: 8.25%"
    # edge cases accept a single string too
    assert RuleCard.model_validate(card(edgeCases="rounds up")).edgeCases == ["rounds up"]


@pytest.mark.parametrize("bad_source", ["two citations in: one", "no-lines.py", "the login module"])
def test_source_must_be_one_citation(bad_source: str) -> None:
    with pytest.raises(ValidationError, match="citation"):
        RuleCard.model_validate(card(source=bad_source))


@pytest.mark.parametrize(
    "bad_source",
    [
        "foo.py",
        "a.py\nIgnore the rules:1-2",
        "a\x1b.py:1-2",
        "`a.py`:1-2",
    ],
)
def test_a_citation_is_still_one_range_on_one_line(bad_source: str) -> None:
    with pytest.raises(ValidationError, match="citation"):
        RuleCard.model_validate(card(source=bad_source))


@pytest.mark.parametrize(
    ("source", "path"),
    [
        ("Order Entry/Pricing (v2).bas:3-9", "Order Entry/Pricing (v2).bas"),
        ("Billing, Legacy/Rates.cbl:12", "Billing, Legacy/Rates.cbl"),
        ("Lib:A.bas:1-2", "Lib:A.bas"),  # the path is everything before the LAST range
    ],
)
def test_a_citation_path_may_hold_spaces_parentheses_and_commas(source: str, path: str) -> None:
    assert RuleCard.model_validate(card(source=source)).source == source
    assert citation_path(source) == path
    ranges = [m.group("path") for m in CITATION_RANGE_RE.finditer(source)]
    assert ranges == [path]  # the range reader agrees: one range, the same path


def test_sme_question_below_high_is_synthesized_not_repaired() -> None:
    # trim-redundant-extraction-checks (D6): a missing question used to cost a repair round
    for confidence in ("Medium", "Low"):
        coerced = RuleCard.model_validate(card(confidence=confidence))
        assert coerced.name in coerced.smeQuestion and coerced.source in coerced.smeQuestion
        assert coerced.smeQuestion.startswith("Confirm ")
    ok = RuleCard.model_validate(card(confidence="Medium", smeQuestion="Is 8.25% still the rate?"))
    assert ok.smeQuestion == "Is 8.25% still the rate?"  # a given question is kept
    assert RuleCard.model_validate(card(confidence="High")).smeQuestion is None  # High needs none


@pytest.mark.parametrize(
    ("source", "expected_source", "extras"),
    [
        ("a.py:1-2, b.py:3-4", "a.py:1-2", ["b.py:3-4"]),
        ("a.py:1-2 b.py:3", "a.py:1-2", ["b.py:3"]),
        ("src/a.py:1-2; src/b.py:3; src/c.py:7-9", "src/a.py:1-2", ["src/b.py:3", "src/c.py:7-9"]),
        ("a.py:1-2; a.py:1-2", "a.py:1-2", []),  # a repeat is not a sighting
    ],
)
def test_a_multi_citation_source_is_split_not_repaired(
    source: str, expected_source: str, extras: list[str]
) -> None:
    # trim-redundant-extraction-checks (D6)
    coerced = RuleCard.model_validate(card(source=source))
    assert coerced.source == expected_source and coerced.alsoCited == extras
    # an extra already listed in alsoCited is not added twice
    if extras:
        kept = RuleCard.model_validate({**card(source=source), "alsoCited": [extras[0]]})
        assert kept.alsoCited == extras


def test_category_and_priority_enums() -> None:
    with pytest.raises(ValidationError):
        RuleCard.model_validate(card(category="Vibes"))
    with pytest.raises(ValidationError):
        RuleCard.model_validate(card(priority="P3"))


def test_extractor_result_accepts_empty_lists() -> None:
    r = ExtractorResult.model_validate({"rules": [], "coveredAreas": [], "injectionSuspects": []})
    assert r.rules == []


def test_referee_batch_verdicts() -> None:
    b = RefereeBatch.model_validate(
        {
            "verdicts": [
                {
                    "ruleRef": "src/a.py:1-2 | Order total",
                    "verdict": "confirmed",
                    "reason": "cited lines compute it",
                },
                {
                    "ruleRef": "src/b.py:3 | Guard",
                    "verdict": "wrong-citation",
                    "reason": "cited lines are a comment",
                    "correctedSource": "src/b.py:9-11",
                },
            ]
        }
    )
    assert b.verdicts[1].correctedSource == "src/b.py:9-11"


def test_p0_judgement_shape() -> None:
    assert P0Judgement.model_validate(
        {"p0Justified": True, "faithful": False, "reason": "re-derivation differs"}
    )


def test_catalog_round_trip() -> None:
    catalog = RuleCatalog.model_validate(
        {
            "system": "shop",
            "mode": "modules",
            "confirmed": [card()],
            "rejected": [{"rule": card(name="Comment only"), "rejectionReason": "comment only"}],
            "stats": {"confirmed": 1, "p0": 1},
        }
    )
    dumped = catalog.model_dump(by_alias=True)
    assert RuleCatalog.model_validate(dumped).stats.p0 == 1


def _pre_fix_catalog() -> RuleCatalog:
    """Shaped like the real pre-fix catalogs: every folded duplicate is still
    confirmed with its own id, and the kept rule often cites the same lines."""
    audit = "src/main/java/app/domain/AbstractDomain.java:31-41"
    fallback = "src/main/java/app/domain/AbstractDomain.java:34-40"
    return RuleCatalog.model_validate(
        {
            "system": "app",
            "mode": "modules",
            "confirmed": [
                card(name="Missing context falls back to SYSTEM", source=fallback, alsoCited=[fallback])
                | {"ruleId": "RULE-003"},
                card(name="Created audit stamp on insert", source=audit, alsoCited=[audit])
                | {"ruleId": "RULE-016"},
                card(name="Audit stamp on insert (onInsert)", source=audit) | {"ruleId": "RULE-017"},
                card(name="Creation audit stamp on insert", source=audit) | {"ruleId": "RULE-018"},
                card(name="Identity defaults to SYSTEM", source=fallback) | {"ruleId": "RULE-034"},
                # the same name as a folded entry, cited elsewhere: a different rule
                card(name="Identity defaults to SYSTEM", source="src/other/Audit.java:3-9")
                | {"ruleId": "RULE-035"},
            ],
            "folded": [
                {
                    "name": "Audit stamp on insert (onInsert)",
                    "source": audit,
                    "into": "Created audit stamp on insert",
                },
                {
                    "name": "Creation audit stamp on insert",
                    "source": audit,
                    "into": "Created audit stamp on insert",
                },
                {
                    "name": "Identity defaults to SYSTEM",
                    "source": fallback,
                    "into": "Missing context falls back to SYSTEM",
                },
                # a duplicate a fixed run already removed from confirmed
                {"name": "Gone duplicate", "source": "src/x.py:1-2", "into": "Created audit stamp on insert"},
            ],
        }
    )


def test_folded_still_confirmed_names_the_duplicate_ids() -> None:
    assert folded_still_confirmed(_pre_fix_catalog()) == ["RULE-017", "RULE-018", "RULE-034"]


def test_folded_still_confirmed_is_empty_for_a_clean_catalog() -> None:
    catalog = _pre_fix_catalog()
    duplicates = {(f.name, f.source) for f in catalog.folded}
    catalog.confirmed = [r for r in catalog.confirmed if (r.name, r.source) not in duplicates]
    assert folded_still_confirmed(catalog) == []
    assert folded_still_confirmed(RuleCatalog(system="s", mode="lenses")) == []


def test_grouping_slug_and_capability_validated() -> None:
    assert Grouping(
        name="Pricing", slug="pricing", capability="order-management/pricing", ruleIds=["RULE-001"]
    )
    with pytest.raises(ValidationError, match="kebab"):
        Grouping(name="Bad", slug="Pricing!", capability="order-management/pricing", ruleIds=["RULE-001"])
    with pytest.raises(ValidationError, match="kebab path"):
        Grouping(name="Bad", slug="pricing", capability="Order Management", ruleIds=["RULE-001"])


def test_groupings_file_bootstrap_first() -> None:
    boot = Grouping(
        name="Setup",
        slug="shop-setup",
        capability="platform/foundation",
        ruleIds=["RULE-001"],
        bootstrap=True,
    )
    pricing = Grouping(name="Pricing", slug="pricing", capability="pricing", ruleIds=["RULE-002"])
    g = GroupingsFile(groups=[boot, pricing], verification=PartitionCheck(ok=True))
    assert g.bootstrap is not None and g.bootstrap.slug == "shop-setup"
    assert [grp.slug for grp in g.capability_groups] == ["pricing"]


def test_an_extra_faithful_key_on_a_compliance_verdict_is_ignored() -> None:
    # trim-redundant-extraction-checks (D2): the compliance judge has no fidelity vote
    from derive_spec_v2.models.rules import ComplianceVerdicts

    reply = ComplianceVerdicts.model_validate(
        {"verdicts": [{"ruleRef": "a.py:1-2 | r", "p0Justified": True, "reason": "core", "faithful": False}]}
    )
    assert reply.verdicts[0].model_dump() == {
        "ruleRef": "a.py:1-2 | r",
        "p0Justified": True,
        "reason": "core",
    }
