"""Rule-card schema validation — the pipeline's data contract."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from derive_spec_v2.models.grouping import Grouping, GroupingsFile, PartitionCheck
from derive_spec_v2.models.rules import (
    ExtractorResult,
    P0Judgement,
    RefereeBatch,
    RuleCard,
    RuleCatalog,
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


@pytest.mark.parametrize("bad_source", ["two citations in: one", "no-lines.py", "src/a.py:1-2; src/b.py:3"])
def test_source_must_be_one_citation(bad_source: str) -> None:
    with pytest.raises(ValidationError, match="citation"):
        RuleCard.model_validate(card(source=bad_source))


def test_sme_question_required_below_high() -> None:
    with pytest.raises(ValidationError, match="smeQuestion"):
        RuleCard.model_validate(card(confidence="Medium"))
    ok = RuleCard.model_validate(card(confidence="Medium", smeQuestion="Is 8.25% still the rate?"))
    assert ok.smeQuestion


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
