"""The `**Legacy**:` line grammar (add-legacy-reference-in-specs D1, D2, D4):
`legacy_line` writes it from a card, `stamp` places it, `strip` removes it, and
`read_line` reads it back."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from conftest import sample_card
from test_propose_pipeline import valid_spec

from derive_spec_v2.spec_grammar import LegacyRef, legacy_line, read_line, stamp, strip

REPO = Path(__file__).resolve().parents[1]

# RULE-012 and RULE-005 as the third Flask RealWorld run carded them
RULE_012 = sample_card(
    "Updating a user changes only the given fields",
    source="conduit/user/views.py:63-64",
    anchor="update_user",
    alsoCited=["conduit/user/views.py:57-66"],
)
RULE_005 = sample_card(
    "Deleting an article needs its author",
    source="conduit/articles/views.py:118-120",
    anchor="delete_article",
    alsoCited=["conduit/articles/views.py:118-120"],
)
MODULE_RULE = sample_card("Config loads at import", source="conduit/settings.py:1-12")
LINE_012 = (
    "**Legacy**: RULE-012 — `conduit/user/views.py:63-64` in `update_user`; "
    "also cited `conduit/user/views.py:57-66`"
)


def spec(name: str, body: str = "The system SHALL keep the given fields.", tail: str = "") -> str:
    return (
        "# Spec Delta\n\n## ADDED Requirements\n\n"
        f"### Requirement: {name}\n\n{body}\n\n"
        "#### Scenario: Updating one field\n\n"
        "- **WHEN** a user updates one field\n- **THEN** the others keep their values\n" + tail
    )


# ---------------------------------------------------------------------------
# the line


def test_rule_012_gets_its_exact_line() -> None:
    assert legacy_line("RULE-012", RULE_012) == LINE_012


def test_a_repeated_sighting_is_dropped() -> None:
    line = legacy_line("RULE-005", RULE_005)
    assert line == "**Legacy**: RULE-005 — `conduit/articles/views.py:118-120` in `delete_article`"
    assert "also cited" not in line


def test_duplicate_sightings_keep_the_first() -> None:
    card = sample_card(source="a.py:1-2", alsoCited=["b.py:3-4", "a.py:1-2", "b.py:3-4", "c.py:5-6"])
    assert legacy_line("RULE-001", card).endswith("; also cited `b.py:3-4`, `c.py:5-6`")


def test_a_card_without_an_anchor_has_no_in_part() -> None:
    assert legacy_line("RULE-030", MODULE_RULE) == "**Legacy**: RULE-030 — `conduit/settings.py:1-12`"


def test_the_anchor_is_written_as_parity_writes_it() -> None:
    card = sample_card(source="a.py:1-2", anchor="  Handler.`post`  " + "x" * 200)
    line = legacy_line("RULE-001", card)
    anchor = read_line(line).anchor
    assert "`" not in anchor and len(anchor) == 160 and anchor.startswith("Handler.'post' x")


# ---------------------------------------------------------------------------
# placement


def test_the_line_goes_between_the_description_and_the_first_scenario() -> None:
    written = stamp(spec("Updating a user (RULE-012)"), {"RULE-012": RULE_012})
    assert (
        "The system SHALL keep the given fields.\n\n" + LINE_012 + "\n\n#### Scenario: Updating one field"
    ) in written


def test_two_keys_give_two_lines_in_the_names_order() -> None:
    cards = {"RULE-017": sample_card(source="a.py:1-2"), "RULE-039": sample_card(source="b.py:3-4")}
    written = stamp(spec("Two rules (RULE-039, RULE-017)"), cards)
    assert (
        "fields.\n\n**Legacy**: RULE-039 — `b.py:3-4`\n\n**Legacy**: RULE-017 — `a.py:1-2`\n\n#### Scenario:"
        in written
    )


def test_a_key_the_change_does_not_hold_gets_no_line() -> None:
    written = stamp(spec("Foreign (RULE-099)"), {"RULE-012": RULE_012})
    assert "**Legacy**" not in written
    assert stamp(spec("No keys at all"), {"RULE-012": RULE_012}) == spec("No keys at all")


def test_a_fenced_level_four_heading_is_not_a_scenario() -> None:
    body = "The system SHALL keep fields.\n\n```markdown\n#### Scenario: an example, not a heading\n```"
    written = stamp(spec("Updating a user (RULE-012)", body=body), {"RULE-012": RULE_012})
    assert "```\n\n" + LINE_012 + "\n\n#### Scenario: Updating one field" in written
    assert written.count("**Legacy**") == 1


def test_a_block_without_a_scenario_gets_the_line_at_its_end() -> None:
    text = (
        "## ADDED Requirements\n\n### Requirement: Updating a user (RULE-012)\n\n"
        "The system SHALL keep fields.\n\n### Requirement: Next (RULE-005)\n\nThe system SHALL delete.\n"
    )
    written = stamp(text, {"RULE-012": RULE_012, "RULE-005": RULE_005})
    assert "keep fields.\n\n" + LINE_012 + "\n\n### Requirement: Next" in written
    assert written.endswith("SHALL delete.\n\n" + legacy_line("RULE-005", RULE_005) + "\n")


def test_a_description_running_into_its_scenario_is_set_off_by_blank_lines() -> None:
    text = (
        "### Requirement: Updating a user (RULE-012)\n"
        "The system SHALL keep fields.\n#### Scenario: One\n- x\n"
    )
    written = stamp(text, {"RULE-012": RULE_012})
    assert written == text.replace("fields.\n", "fields.\n\n" + LINE_012 + "\n")
    assert strip(written) == text


def test_the_drafts_own_line_is_replaced() -> None:
    body = "The system SHALL keep fields.\n\n**Legacy**: RULE-012 — `conduit/user/views.py:1-2` in `wrong`"
    written = stamp(spec("Updating a user (RULE-012)", body=body), {"RULE-012": RULE_012})
    assert written.count("**Legacy**") == 1 and LINE_012 in written and "views.py:1-2" not in written


def test_stamp_is_idempotent() -> None:
    once = stamp(spec("Updating a user (RULE-012)"), {"RULE-012": RULE_012})
    assert stamp(once, {"RULE-012": RULE_012}) == once


def test_a_fenced_legacy_line_is_left_alone() -> None:
    fenced = "The system SHALL show:\n\n```\n**Legacy**: RULE-001 — `x.py:1-2`\n```"
    text = spec("Example (RULE-012)", body=fenced)
    assert strip(text) == text
    assert stamp(text, {"RULE-012": RULE_012}).count("**Legacy**") == 2


# ---------------------------------------------------------------------------
# the round trip over real specs


def _keyed(text: str) -> str:
    """Every requirement heading of a real spec, ended with a key."""
    return re.sub(r"^(### Requirement: .+?)\s*$", r"\1 (RULE-001, RULE-002)", text, flags=re.MULTILINE)


CORPUS = sorted((REPO / "openspec").rglob("spec.md"))


@pytest.mark.parametrize("path", CORPUS, ids=lambda p: str(p.relative_to(REPO / "openspec")))
def test_strip_undoes_stamp_on_every_repo_spec(path: Path) -> None:
    text = _keyed(path.read_text(encoding="utf-8"))
    cards = {"RULE-001": RULE_012, "RULE-002": MODULE_RULE}
    written = stamp(text, cards)
    blocks = len(re.findall(r"^### Requirement: ", text, flags=re.MULTILINE))
    assert written.count("\n**Legacy**: RULE-001 ") == blocks
    assert strip(written) == text
    assert stamp(written, cards) == written


@pytest.mark.parametrize("keys", [("RULE-001",), ("RULE-001", "RULE-002")])
def test_strip_undoes_stamp_on_the_stub_drafts(keys: tuple[str, ...]) -> None:
    text = valid_spec("ordering", keys)
    written = stamp(text, {"RULE-001": RULE_012, "RULE-002": RULE_005})
    assert written.count("**Legacy**") == len(keys)
    assert strip(written) == text


def test_the_corpus_is_real() -> None:
    assert len(CORPUS) > 20


# ---------------------------------------------------------------------------
# reading


def test_the_written_line_reads_back() -> None:
    assert read_line(LINE_012) == LegacyRef(
        key="RULE-012",
        ranges=("conduit/user/views.py:63-64", "conduit/user/views.py:57-66"),
        anchor="update_user",
        line=LINE_012,
    )


def test_reading_tolerates_hand_edits() -> None:
    ref = read_line("**legacy**:   see `a b/c (v2).py:3-9` and `notes`; `d.py:4`")
    assert ref is not None
    assert ref.key == "" and ref.ranges == ("a b/c (v2).py:3-9", "d.py:4") and ref.anchor == ""
    hand = read_line("**Legacy**: derive-x/h1 — `a.py:1-2` in `a.py:5-6`")
    assert hand.key == "derive-x/h1" and hand.ranges == ("a.py:1-2",) and hand.anchor == "a.py:5-6"
    assert read_line("Legacy: RULE-012 — `a.py:1-2`") is None
    assert read_line("    **Legacy**: RULE-012 — `a.py:1-2`") is None  # indented code, not a line
