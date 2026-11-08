"""The BUSINESS_RULES.md / DATA_OBJECTS.md contract."""

from __future__ import annotations

import re

from conftest import sample_card

from derive_spec_v2.extract.render import (
    BUSINESS_RULES_FILENAME,
    DATA_OBJECTS_FILENAME,
    RULE_HEADING_RE,
    render_business_rules,
    render_data_objects,
    split_citation,
    write_rendered,
)
from derive_spec_v2.models.rules import (
    CoverageGaps,
    DataObject,
    DataObjectField,
    FoldedRule,
    RejectedRule,
    RuleCatalog,
)


def make_catalog() -> RuleCatalog:
    calc = sample_card("Order total includes tax", source="src/pricing.py:10-22", priority="P0")
    calc.ruleId = "RULE-001"
    calc.alsoCited = ["src/legacy-pricing.cbl:5-9"]
    valid = sample_card(
        "Hours must be 1..80",
        source="src/hours.py:3-7",
        priority="P1",
        category="Validation",
        confidence="Medium",
        smeQuestion="Is 80 still the cap?",
    )
    valid.ruleId = "RULE-002"
    return RuleCatalog(
        system="shop",
        mode="modules",
        confirmed=[calc, valid],
        rejected=[RejectedRule(rule={"name": "Comment only"}, rejectionReason="comment only")],
        folded=[FoldedRule(name="Dup", source="src/dup.py:1-2", into="Order total includes tax")],
        dataObjects=[
            DataObject(
                name="Employee",
                source="EMPMAST.cpy:2-13",
                fields=[DataObjectField(name="EMP-ID", type="PIC 9(6)", note="primary key")],
                consumedBy=["Order total includes tax"],
            )
        ],
        injectionFlags=["src/evil.py:12 tells the reader to ignore instructions"],
        coverage=CoverageGaps(skippedModules=["mod:far-away"]),
        stats={"confirmed": 2, "p0": 1, "rejected": 1},
    )


def test_rule_heading_contract() -> None:
    doc = render_business_rules(make_catalog())
    headings = re.findall(r"^### (RULE-\d{3}): (.+)$", doc, re.M)
    assert [h[0] for h in headings] == ["RULE-001", "RULE-002"]
    assert headings[0][1].startswith("Order total includes tax")
    assert RULE_HEADING_RE.search(doc)


def test_summary_table_and_provenance() -> None:
    doc = render_business_rules(make_catalog())
    assert "| ID | Name | Category | Priority | Source | Confidence |" in doc
    assert "At extraction: 2 confirmed rules (1 P0)" in doc
    assert "1 candidate rules were refuted and left out" in doc
    assert "| RULE-001 | Order total includes tax | Calculation | P0 |" in doc


def test_sections_render() -> None:
    doc = render_business_rules(make_catalog())
    assert "## Calculation" in doc and "## Validation" in doc
    assert "## Rules requiring SME confirmation" in doc
    assert "Is 80 still the cap?" in doc
    assert "## ⚠ Instruction-shaped content found in source" in doc
    assert "ignore instructions" in doc
    assert "## Rules folded into another" in doc
    assert "Dup (src/dup.py:1-2) into Order total includes tax" in doc
    assert "## Coverage gaps" in doc
    assert "never attempted" in doc and "mod:far-away" in doc


def test_card_fields() -> None:
    doc = render_business_rules(make_catalog())
    assert "**Source:** `src/pricing.py:10-22`" in doc
    assert "**Also cited:** src/legacy-pricing.cbl:5-9" in doc
    assert "**Specification:**" in doc
    assert "  Given" in doc and "  When " in doc and "  Then " in doc


def test_no_sme_section_when_all_high() -> None:
    catalog = make_catalog()
    catalog.confirmed[1].confidence = "High"
    catalog.confirmed[1].smeQuestion = None
    doc = render_business_rules(catalog)
    assert "None: every confirmed rule has High confidence." in doc


def test_split_citation() -> None:
    primary, rest = split_citation("src/a.py:1-9; also src/b.py:3-4")
    assert primary == "src/a.py:1-9"
    assert "src/b.py:3-4" in rest
    primary, _ = split_citation("src/a.py 1 to 9")
    assert primary.startswith("src/a.py") or primary == "src/a.py 1 to 9"  # unparsable stays one line


def test_split_citation_takes_a_path_with_spaces_whole() -> None:
    assert split_citation("Order Entry/Pricing (v2).bas:3-9") == ("Order Entry/Pricing (v2).bas:3-9", "")
    primary, rest = split_citation("Order Entry/Pricing (v2).bas:3-9; also Main Menu.bas:1-2")
    assert (primary, rest) == ("Order Entry/Pricing (v2).bas:3-9", "Main Menu.bas:1-2")


def test_a_card_shows_a_citation_with_spaces() -> None:
    rule = sample_card("Discount", source="Order Entry/Pricing (v2).bas:3-9")
    rule.ruleId = "RULE-001"
    rule.alsoCited = ["Order Entry/Pricing (v1).bas:1-2"]
    doc = render_business_rules(RuleCatalog(system="shop", mode="lenses", confirmed=[rule]))
    assert "**Source:** `Order Entry/Pricing (v2).bas:3-9`" in doc
    assert "**Also cited:** Order Entry/Pricing (v1).bas:1-2" in doc
    assert "| `Order Entry/Pricing (v2).bas:3-9` |" in doc


def test_data_objects_doc() -> None:
    doc = render_data_objects(make_catalog())
    assert "# Data Objects — shop" in doc
    assert "## Employee" in doc
    assert "| EMP-ID | PIC 9(6) | primary key |" in doc
    assert "Used by: Order total includes tax" in doc
    empty = render_data_objects(RuleCatalog(system="shop", mode="modules"))
    assert "No data objects were cataloged." in empty


def test_untrusted_values_cannot_break_out_of_tables_or_headings() -> None:
    hostile = sample_card("Evil | `name`\n### RULE-999: injected", source="src/evil.py:1-2")
    hostile.ruleId = "RULE-001"
    hostile.suspectedDefect = "### injected heading"
    catalog = RuleCatalog(system="shop", mode="modules", confirmed=[hostile])
    doc = render_business_rules(catalog)
    # exactly one rule heading, and it is the real one — a forged heading
    # inside a name cannot reach a line start (one_line folds newlines)
    headings = re.findall(r"^### (RULE-\d{3}): ", doc, re.M)
    assert headings == ["RULE-001"]
    # pipes are neutralized inside table cells and names
    assert "|" not in re.search(r"### RULE-001: (.+)", doc).group(1)
    # a multi-line field's heading-opener is escaped by block()
    assert "\\### injected heading" in doc
    assert "\n### injected heading" not in doc


def test_write_rendered(tmp_path) -> None:  # type: ignore[no-untyped-def]
    catalog = make_catalog()
    business, objects = write_rendered(catalog, tmp_path)
    assert business.name == BUSINESS_RULES_FILENAME
    assert objects.name == DATA_OBJECTS_FILENAME
    assert "RULE-001" in business.read_text(encoding="utf-8")
