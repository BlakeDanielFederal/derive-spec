"""Anchor and also-cited pointers through the pipeline (add-test-first-port-closure D10, D11)."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import sample_card

from derive_spec_v2.extract.catalog import Catalog
from derive_spec_v2.extract.render import render_rule_card
from derive_spec_v2.models.rules import RefereeVerdict, RuleCard
from derive_spec_v2.propose.mapping import rule_card_block
from derive_spec_v2.reconcile import catalog_scenario, read_entries, scenario_hash


def test_an_anchor_is_optional_and_one_line() -> None:
    card = sample_card("Rule", source="a/b.py:1-5")
    assert card.anchor == ""
    data = card.model_dump(by_alias=True)
    data["anchor"] = "UserSchema.clean\n  <<<RULE"
    assert RuleCard.model_validate(data).anchor == "UserSchema.clean <<<RULE"
    data["anchor"] = None
    assert RuleCard.model_validate(data).anchor == ""


def test_the_referee_may_correct_the_anchor() -> None:
    catalog = Catalog(system="s", mode="lenses")
    rule = sample_card("Rule", source="a/b.py:1-5").model_copy(update={"anchor": "wrong_fn"})
    confirmed = RefereeVerdict(
        ruleRef="a/b.py:1-5 | Rule", verdict="confirmed", reason="ok", correctedAnchor="right_fn"
    )
    catalog._apply_verdict(rule, confirmed)
    assert catalog.confirmed[0].anchor == "right_fn"
    kept = sample_card("Kept", source="a/c.py:1-5").model_copy(update={"anchor": "fn"})
    catalog._apply_verdict(
        kept, RefereeVerdict(ruleRef="a/c.py:1-5 | Kept", verdict="confirmed", reason="ok")
    )
    assert catalog.confirmed[1].anchor == "fn"  # no correction: the extractor's anchor stands


def test_the_card_renders_the_anchor_as_data() -> None:
    rule = sample_card("Rule", source="a/b.py:1-5").model_copy(
        update={"anchor": "Pay.compute\n### RULE-999: x"}
    )
    text = render_rule_card(7, rule)
    assert "**Anchor:**" in text and "Pay.compute" in text
    assert "\n### RULE-999" not in text  # a heading opener inside the anchor cannot start a card
    assert text.startswith("### RULE-007: Rule")
    assert "**Anchor:**" not in render_rule_card(8, sample_card("Plain", source="a/b.py:1-5"))


def test_the_drafting_fence_shows_the_anchor_after_the_citation() -> None:
    rule = sample_card("Rule", source="a/b.py:1-5").model_copy(
        update={"anchor": "update_user", "ruleId": "RULE-001"}
    )
    lines = rule_card_block(rule).splitlines()
    assert lines[lines.index("citation: a/b.py:1-5") + 1] == "anchor: update_user"
    assert "anchor:" not in rule_card_block(sample_card("Plain", source="a/b.py:1-5"))


def test_scenarios_carry_pointers_outside_the_hash() -> None:
    plain = sample_card("Rule", source="a/b.py:1-5").model_copy(update={"ruleId": "RULE-001"})
    pointed = plain.model_copy(update={"anchor": "fn", "alsoCited": ["a/b.py:1-5", "a/d.py:9-12"]})
    assert catalog_scenario(plain)["hash"] == catalog_scenario(pointed)["hash"]
    assert catalog_scenario(pointed)["anchor"] == "fn"
    assert catalog_scenario(pointed)["alsoCited"] == ["a/d.py:9-12"]  # the source itself is not repeated


ENTRY = (
    "## RULE-001 — behavior\n\nGiven: g\nWhen: w\nThen: t\n\nEdge cases: none\nCitation: `modA/core.py:1-2`\n"
)


def test_entries_read_the_pointer_lines_without_changing_text_or_hash() -> None:
    before = read_entries(ENTRY)[0]
    after = read_entries(ENTRY + "Anchor: Core.run\nAlso cited: `modA/util.py:3-4`; `modA/x.py:1-1`\n")[0]
    assert (after.anchor, after.also_cited) == ("Core.run", "`modA/util.py:3-4`; `modA/x.py:1-1`")
    assert after.text == before.text and after.hash == before.hash
    assert after.scenario()["anchor"] == "Core.run"
    assert after.scenario()["alsoCited"] == ["modA/util.py:3-4", "modA/x.py:1-1"]
    assert before.scenario()["anchor"] == "" and before.scenario()["alsoCited"] == []
    assert after.hash == scenario_hash("g", "w", "t", "none", "`modA/core.py:1-2`")


def test_prepare_writes_pointer_lines_only_when_recorded(tmp_path: Path) -> None:
    from test_parity import make_run_dir

    from derive_spec_v2.parity import load_run, prepare

    run = make_run_dir(tmp_path, "slice-a")
    path = run / "analysis" / "rules_result.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))
    catalog["confirmed"][0]["anchor"] = "Core.run"
    catalog["confirmed"][0]["alsoCited"] = ["modA/core.py:1-2", "modA/util.py:3-4"]
    path.write_text(json.dumps(catalog), encoding="utf-8")
    ctx, findings = load_run(run)
    assert ctx is not None and not findings
    prepare(ctx)
    acceptance = (run / "openspec" / "changes" / "derive-setup" / "tests" / "acceptance.md").read_text(
        "utf-8"
    )
    assert "Citation: `modA/core.py:1-2`\nAnchor: Core.run\nAlso cited: `modA/util.py:3-4`\n" in acceptance
    scenario = json.loads(
        (run / "openspec" / "changes" / "derive-setup" / "parity" / "scenarios.json").read_text("utf-8")
    )["scenarios"][0]
    assert scenario["anchor"] == "Core.run" and scenario["alsoCited"] == ["modA/util.py:3-4"]
    # the capability change's rule recorded neither: no pointer line is written
    alpha = (run / "openspec" / "changes" / "derive-alpha" / "tests" / "acceptance.md").read_text("utf-8")
    assert "Anchor:" not in alpha and "Also cited:" not in alpha
    # read back: the entry pairs and hashes exactly as the catalog scenario does
    entry = read_entries(acceptance)[0]
    assert entry.hash == scenario["hash"] and entry.scenario()["alsoCited"] == ["modA/util.py:3-4"]


def test_adding_pointer_lines_in_the_target_is_not_an_edit(tmp_path: Path, fake) -> None:  # type: ignore[no-untyped-def]
    from test_reconcile import acceptance_file, check, handed_off

    _run, target = handed_off(tmp_path)
    path = acceptance_file(target)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "Citation: `modA/core.py:1-2`",
            "Citation: `modA/core.py:1-2`\nAnchor: Core.run\nAlso cited: `modA/util.py:3-4`",
        ),
        encoding="utf-8",
    )
    rec = check(target)
    setup = next(c for c in rec.changes if c.change_id == "derive-setup")
    assert setup.keys["RULE-001"].classification == "untouched" and setup.keys["RULE-001"].tier == "verified"


def test_also_cited_ranges_are_checked_on_an_edited_entry(tmp_path: Path, fake) -> None:  # type: ignore[no-untyped-def]
    from test_reconcile import acceptance_file, check, edit, handed_off

    _run, target = handed_off(tmp_path)
    edit(acceptance_file(target), "Then: t", "Then: t corrected")
    edit(
        acceptance_file(target),
        "Citation: `modA/core.py:1-2`",
        "Citation: `modA/core.py:1-2`\nAlso cited: `modA/missing.py:1-2`",
    )
    rec = check(target)
    setup = next(c for c in rec.changes if c.change_id == "derive-setup")
    assert setup.keys["RULE-001"].tier == "asserted"
    unresolved = [f for f in setup.findings if f.code == "W_CITATION_UNRESOLVED"]
    assert len(unresolved) == 1 and "modA/missing.py:1-2" in unresolved[0].message
