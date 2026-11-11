"""Reconciliation: readers, key pairing, classification, citations, the check."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from conftest import FakeOpenSpec
from test_handoff import make_run, make_target, tree
from test_parity import make_run_dir, run_harness
from typer.testing import CliRunner

from derive_spec_v2.cli import app
from derive_spec_v2.extract.pipeline import MODULES_FILENAME
from derive_spec_v2.handoff import run_handoff
from derive_spec_v2.models.disposition import DispositionEntry, append_entries, load_store, store_path
from derive_spec_v2.models.handoff import load_record, record_path
from derive_spec_v2.models.parity import parity_path
from derive_spec_v2.parity import load_run, prepare
from derive_spec_v2.reconcile import (
    ChangeText,
    KeyResult,
    Reconciliation,
    catalog_scenario,
    citation_ranges,
    cited_paths,
    key_findings,
    read_entries,
    read_requirements,
    reconcile,
    requirement_keys,
    resolve_pair,
    scenario_hash,
    unresolved_ranges,
)
from derive_spec_v2.textio import write_text_atomic
from derive_spec_v2.tracker import Feature, TrackerConfig, TrackerItem, build_rollup, discover_runs
from derive_spec_v2.tracker.views import strip_stamp, write_views
from derive_spec_v2.tracker.watch import watch

# a ds2-drafted spec (Flask RealWorld run, derive-article-authoring-lifecycle), trimmed
DRAFTED_SPEC = """# Spec Delta

## ADDED Requirements

### Requirement: Only the author can update an article (RULE-017, RULE-039)
The system SHALL allow an authenticated user to update an article
only if they authored it. When no article with the given slug exists for that user,
the system MUST respond 404 with the message "Article not found" and change nothing.

#### Scenario: Author updates own article
- **WHEN** the author of an article updates it by slug
- **THEN** the supplied changes are saved and the updated article is returned

#### Scenario: Unknown slug
- **WHEN** an authenticated user updates a slug that no article uses
- **THEN** the system responds 404 "Article not found"

### Requirement: Changing the title keeps the slug (RULE-039)
The system SHALL keep an article's slug when its title changes.

#### Scenario: Retitled article
- **WHEN** the author changes the title
- **THEN** the slug is unchanged
"""


# ---------------------------------------------------------------------------
# 1.2 readers


def test_requirement_blocks_read_through_their_scenarios() -> None:
    blocks = read_requirements(DRAFTED_SPEC, "specs/authoring/spec.md")
    assert [b.keys for b in blocks] == [("RULE-017", "RULE-039"), ("RULE-039",)]
    assert blocks[0].name == "Only the author can update an article (RULE-017, RULE-039)"
    assert '404 "Article not found"' in blocks[0].text and "Retitled" not in blocks[0].text
    assert blocks[1].text.endswith("**THEN** the slug is unchanged")
    assert blocks[0].path == "specs/authoring/spec.md"


def test_a_rewrapped_paragraph_reads_identically() -> None:
    rewrapped = DRAFTED_SPEC.replace(
        "only if they authored it. When no article",
        "only if they\n   authored it.    When no\narticle",
    )
    assert rewrapped != DRAFTED_SPEC
    assert read_requirements(rewrapped) == read_requirements(DRAFTED_SPEC)


def test_requirement_keys_come_from_the_name_suffix() -> None:
    assert requirement_keys("Favorites count (RULE-007)") == ("RULE-007",)
    assert requirement_keys("Two rules (RULE-017, RULE-039)") == ("RULE-017", "RULE-039")
    assert requirement_keys("Missed rule (derive-article-favorites/h1)") == ("derive-article-favorites/h1",)
    assert requirement_keys("Favorites count") == ()
    assert requirement_keys("Optional thing (optional)") == ()


def test_prepare_generated_entries_read_back(tmp_path: Path) -> None:
    run = make_run_dir(tmp_path, "run-a")
    ctx, _ = load_run(run)
    assert ctx is not None
    prepare(ctx)
    text = (run / "openspec" / "changes" / "derive-setup" / "tests" / "acceptance.md").read_text(
        encoding="utf-8"
    )
    entries = read_entries(text)
    assert [e.key for e in entries] == ["RULE-001"]
    entry = entries[0]
    assert (entry.name, entry.given, entry.when, entry.then) == ("Rule one", "g", "w", "t")
    assert entry.edge == "none" and entry.citation == "`modA/core.py:1-2`"
    # the entry prepare rendered hashes the same as the rule card it came from
    rule = next(r for r in ctx.catalog.confirmed if r.ruleId == "RULE-001")
    assert entry.hash == catalog_scenario(rule)["hash"]
    assert entry.scenario() == catalog_scenario(rule)


def test_entry_fields_survive_wrapping_and_banners() -> None:
    text = """<!-- exported by ds2 handoff from run r at t
     Legacy evidence for this change. -->

# Acceptance — derive-x

Intro text that is not an entry.

## RULE-010 — Comment updatedAt equals creation time

Given: a comment
  created at T
When: it is read
Then: updatedAt == T

Edge cases: createdAt is writable; the default is overridden
Citation: `conduit/articles/models.py:103-110`

## Notes

Not an entry either.
"""
    (entry,) = read_entries(text)
    assert entry.key == "RULE-010" and entry.given == "a comment created at T"
    assert entry.edge == "createdAt is writable; the default is overridden"
    assert "Not an entry" not in entry.text
    assert entry.scenario()["edgeCases"] == ["createdAt is writable", "the default is overridden"]


def test_a_section_after_a_rule_is_not_part_of_the_last_entry() -> None:
    """Seen in a real hand port: a verification checklist appended after `---`."""
    entry = "## RULE-057 — Protected endpoints\n\n" + _entry("RULE-057").split("\n\n", 1)[1]
    appended = entry + "\n---\n\n## Verification checklist\n\n| Requirement | Test |\n|---|---|\n"
    assert read_entries(appended) == read_entries(entry)
    assert read_entries(entry + "\n***\nnotes\n") == read_entries(entry)


def test_scenario_hash_ignores_whitespace_and_none() -> None:
    a = scenario_hash("g", "w", "t", "none", "`a.py:1-2`")
    assert a == scenario_hash(" g ", "w\n", "t", "", "a.py:1-2")
    assert a != scenario_hash("g", "w", "t2", "", "a.py:1-2")


# ---------------------------------------------------------------------------
# 1.3 key pairing


def _change(spec: str, acceptance: str | None) -> ChangeText:
    return ChangeText(
        requirements=read_requirements(spec),
        entries=read_entries(acceptance) if acceptance is not None else [],
        has_acceptance=acceptance is not None,
    )


def _entry(key: str, then: str = "t", citation: str = "a.py:1-2") -> str:
    return (
        f"## {key} — behavior\n\nGiven: g\nWhen: w\nThen: {then}\n\n"
        f"Edge cases: none\nCitation: `{citation}`\n\n"
    )


def _req(name: str, then: str = "it behaves") -> str:
    return (
        f"### Requirement: {name}\nThe system SHALL behave.\n\n"
        f"#### Scenario: It behaves\n- **WHEN** it runs\n- **THEN** {then}\n\n"
    )


def _key_codes(change_id: str, change: ChangeText) -> list[str]:
    return [f.element for f in key_findings(change_id, change)]


def test_shared_and_spanning_keys_pair_cleanly() -> None:
    change = _change(
        DRAFTED_SPEC + _req("Repeated tags are added once (RULE-023)") + _req("Slug is unique (RULE-023)"),
        _entry("RULE-017") + _entry("RULE-023") + _entry("RULE-039"),
    )
    assert key_findings("derive-article-authoring-lifecycle", change) == []


def test_a_requirement_without_a_key_is_an_error() -> None:
    change = _change(_req("Favorites count"), _entry("RULE-007"))
    (finding,) = key_findings("derive-article-favorites", change)
    assert finding.code == "E_HANDOFF_KEY" and "Favorites count" in finding.message
    assert "derive-article-favorites" in finding.message


def test_a_key_with_two_entries_is_an_error() -> None:
    change = _change(_req("Count (RULE-007)"), _entry("RULE-007") + _entry("RULE-007", then="t2"))
    assert _key_codes("derive-x", change) == ["RULE-007"]


def test_a_borrowed_hand_key_is_an_error() -> None:
    key = "derive-article-favorites/h1"
    change = _change(_req(f"Missed rule ({key})"), _entry(key))
    (finding,) = key_findings("derive-article-comments", change)
    assert finding.element == key
    assert "derive-article-comments" in finding.message and "derive-article-favorites" in finding.message


def test_a_requirement_key_without_an_entry_is_an_error() -> None:
    change = _change(_req("Count (RULE-007)") + _req("Other (RULE-008)"), _entry("RULE-008"))
    assert _key_codes("derive-x", change) == ["RULE-007"]


def test_a_missing_acceptance_file_flags_every_requirement() -> None:
    change = _change(_req("Count (RULE-007)") + _req("Other (RULE-008)"), None)
    assert sorted(_key_codes("derive-x", change)) == ["RULE-007", "RULE-008"]


# ---------------------------------------------------------------------------
# a handed-off pair: run-a (derive-setup: RULE-001, derive-alpha: RULE-002) → target


def handed_off(tmp_path: Path) -> tuple[Path, Path]:
    run = make_run(tmp_path, failed=False)
    legacy = tmp_path / "legacy-src" / "modA"
    legacy.mkdir(parents=True)
    for name in ("core.py", "util.py"):
        (legacy / name).write_text("".join(f"line {n}\n" for n in range(1, 41)), encoding="utf-8")
    target = make_target(tmp_path)
    outcome = run_handoff(run, target)
    assert outcome.exit_code == 0, [f.render() for f in outcome.findings]
    return run, target


def spec_file(target: Path, change: str = "derive-setup", capability: str = "platform/foundation") -> Path:
    return target / "openspec" / "changes" / change / "specs" / capability / "spec.md"


def acceptance_file(target: Path, change: str = "derive-setup") -> Path:
    return target / "openspec" / "changes" / change / "tests" / "acceptance.md"


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, (path, old)
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def move_rule_001(target: Path, into: str = "derive-alpha", capability: str = "cap") -> None:
    """The operator moves RULE-001's requirement and entry, unedited, out of derive-setup."""
    setup_spec, setup_acc = spec_file(target), acceptance_file(target)
    head, requirement = setup_spec.read_text(encoding="utf-8").split("### Requirement:", 1)
    setup_spec.write_text(head, encoding="utf-8")
    spec = spec_file(target, into, capability)
    spec.write_text(spec.read_text(encoding="utf-8") + "\n### Requirement:" + requirement, encoding="utf-8")
    head, entry = setup_acc.read_text(encoding="utf-8").split("## RULE-001", 1)
    setup_acc.write_text(head, encoding="utf-8")
    acc = acceptance_file(target, into)
    acc.write_text(acc.read_text(encoding="utf-8") + "\n## RULE-001" + entry, encoding="utf-8")


def check(path: Path) -> Reconciliation:
    pair, findings = resolve_pair(path)
    assert pair is not None, [f.render() for f in findings]
    return reconcile(pair)


def result_for(rec: Reconciliation, key: str, change: str = "derive-setup") -> KeyResult:
    return next(c for c in rec.changes if c.change_id == change).keys[key]


def codes_for(rec: Reconciliation) -> list[str]:
    return sorted(f.code for f in rec.findings)


def back(run: Path, key: str, disposition: str, note: str = "why") -> None:
    append_entries(run, [DispositionEntry(ruleId=key, disposition=disposition, note=note)])


# ---------------------------------------------------------------------------
# 2.1 discovery and the pair


def test_port_changes_are_found_active_archived_and_hand_written(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    changes = target / "openspec" / "changes"
    (changes / "archive").mkdir(exist_ok=True)
    (changes / "derive-alpha").rename(changes / "archive" / "2026-11-06-derive-alpha")
    hand = changes / "derive-hand"
    write_text_atomic(hand / ".openspec.yaml", "schema: legacy-port\ncreated: 2026-11-06\n")
    write_text_atomic(
        hand / "specs" / "cap" / "spec.md", "## ADDED Requirements\n\n" + _req("New (derive-hand/h1)")
    )
    write_text_atomic(hand / "tests" / "acceptance.md", _entry("derive-hand/h1", citation="modA/core.py:1-3"))
    ci = changes / "add-ci-pipeline"
    write_text_atomic(ci / ".openspec.yaml", "schema: spec-driven\n")
    write_text_atomic(ci / "proposal.md", "# CI\n")

    rec = check(target)
    assert [(c.change_id, c.location, c.origin) for c in rec.changes] == [
        ("derive-hand", "active", "hand-written"),
        ("derive-setup", "active", "exported"),
        ("derive-alpha", "archived", "exported"),
    ]
    assert result_for(rec, "RULE-002", "derive-alpha").classification == "untouched"
    hand_key = result_for(rec, "derive-hand/h1", "derive-hand")
    assert (hand_key.classification, hand_key.tier) == ("added", "resolved")


def test_run_and_target_give_the_same_report(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    assert check(run).payload() == check(target).payload()


def test_a_run_never_handed_off_is_a_setup_error(tmp_path: Path) -> None:
    run = make_run(tmp_path, failed=False)
    pair, findings = resolve_pair(run)
    assert pair is None and [f.code for f in findings] == ["E_CONFIG"]
    assert "ds2 handoff export" in findings[0].message


def test_a_dangling_pointer_is_a_setup_error(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    run.rename(tmp_path / "moved-run")
    pair, findings = resolve_pair(target)
    assert pair is None and [f.code for f in findings] == ["E_CONFIG"]


def test_a_plain_directory_is_a_setup_error(tmp_path: Path) -> None:
    pair, findings = resolve_pair(tmp_path)
    assert pair is None and [f.code for f in findings] == ["E_CONFIG"]


# ---------------------------------------------------------------------------
# 2.2 classification


def test_a_fresh_handoff_is_all_untouched_and_verified(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    rec = check(target)
    assert rec.findings == []
    assert {(k.key, k.classification, k.tier) for c in rec.changes for k in c.keys.values()} == {
        ("RULE-001", "untouched", "verified"),
        ("RULE-002", "untouched", "verified"),
    }


def test_a_correction_edits_both_files(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    edit(acceptance_file(target), "Then: t", "Then: t corrected")
    edit(acceptance_file(target), "modA/core.py:1-2", "modA/core.py:3-9")
    edit(spec_file(target), "**THEN** it behaves", "**THEN** it behaves as corrected")
    rec = check(target)
    key = result_for(rec, "RULE-001")
    assert (key.classification, key.tier) == ("correction", "resolved")
    assert rec.findings == []
    assert key.scenario is not None and key.scenario["expected"] == "t corrected"


def test_a_deviation_needs_a_change_disposition(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    edit(spec_file(target), "**THEN** it behaves", "**THEN** it behaves differently")
    rec = check(target)
    assert result_for(rec, "RULE-001").classification == "deviation"
    assert result_for(rec, "RULE-001").tier == "verified"
    assert codes_for(rec) == ["W_HANDOFF_DEVIATION_UNBACKED"]
    back(run, "RULE-001", "change")
    assert codes_for(check(target)) == []


def test_fixed_evidence_leaves_a_stale_spec(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    edit(acceptance_file(target), "Then: t", "Then: t corrected")
    rec = check(target)
    assert result_for(rec, "RULE-001").classification == "evidence-only"
    assert codes_for(rec) == ["W_HANDOFF_SPEC_STALE"]


def test_a_refuted_rule_leaves_both_files(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    spec = spec_file(target)
    spec.write_text(spec.read_text(encoding="utf-8").split("### Requirement:")[0], encoding="utf-8")
    acc = acceptance_file(target)
    acc.write_text(acc.read_text(encoding="utf-8").split("## RULE-001")[0], encoding="utf-8")
    rec = check(target)
    key = result_for(rec, "RULE-001")
    assert (key.classification, key.tier, key.in_parity) == ("refuted", None, False)
    assert codes_for(rec) == []


def test_an_omission_needs_a_skip(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    spec = spec_file(target)
    spec.write_text(spec.read_text(encoding="utf-8").split("### Requirement:")[0], encoding="utf-8")
    rec = check(target)
    key = result_for(rec, "RULE-001")
    assert (key.classification, key.in_parity) == ("omitted", True)
    assert codes_for(rec) == ["W_HANDOFF_DEVIATION_UNBACKED"]
    back(run, "RULE-001", "skip")
    rec = check(target)
    assert codes_for(rec) == [] and result_for(rec, "RULE-001").in_parity is False


def test_a_missed_rule_added_in_place(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    key = "derive-setup/h1"
    spec = spec_file(target)
    spec.write_text(
        spec.read_text(encoding="utf-8") + "\n" + _req(f"Missed behavior ({key})"), encoding="utf-8"
    )
    acc = acceptance_file(target)
    acc.write_text(
        acc.read_text(encoding="utf-8") + "\n" + _entry(key, citation="modA/util.py:5-7"), encoding="utf-8"
    )
    rec = check(target)
    added = result_for(rec, key)
    assert (added.classification, added.tier, added.derived) == ("added", "resolved", False)
    assert result_for(rec, "RULE-001").classification == "untouched"
    assert codes_for(rec) == []


def test_a_moved_key_is_judged_moved_across_the_target(
    tmp_path: Path, fake: FakeOpenSpec, port_order: str
) -> None:
    """8.8 (D24): per change, reconcile still reads the move as refuted + added; across
    the target (the rule carry and the tracker share) both sides are `moved`."""
    run, target = handed_off(tmp_path)
    move_rule_001(target)
    _add_hand_key(target)
    rec = check(run)
    assert result_for(rec, "RULE-001").classification == "refuted"
    assert result_for(rec, "RULE-001", "derive-alpha").classification == "added"
    judged = {(change.change_id, key): judgment for change, key, _result, judgment in rec.judged()}
    assert judged == {
        ("derive-alpha", "RULE-001"): "moved",
        ("derive-alpha", "RULE-002"): "untouched",
        ("derive-setup", "RULE-001"): "moved",
        ("derive-setup", "derive-setup/h1"): "added",
    }


def test_removing_only_the_evidence_is_a_key_error(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    acc = acceptance_file(target)
    acc.write_text(acc.read_text(encoding="utf-8").split("## RULE-001")[0], encoding="utf-8")
    rec = check(target)
    key = result_for(rec, "RULE-001")
    assert (key.classification, key.in_parity) == (None, False)
    assert codes_for(rec) == ["E_HANDOFF_KEY"]


# ---------------------------------------------------------------------------
# 2.3 citations


def test_a_range_past_end_of_file_is_unresolved(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    key = "derive-setup/h1"
    spec = spec_file(target)
    spec.write_text(spec.read_text(encoding="utf-8") + "\n" + _req(f"Missed ({key})"), encoding="utf-8")
    acc = acceptance_file(target)
    acc.write_text(
        acc.read_text(encoding="utf-8") + "\n" + _entry(key, citation="modA/core.py:30-900"), encoding="utf-8"
    )
    rec = check(target)
    assert result_for(rec, key).tier == "asserted"
    (finding,) = rec.findings
    assert finding.code == "W_CITATION_UNRESOLVED" and finding.element == key
    assert "modA/core.py:30-900" in finding.message


def test_a_path_escaping_the_root_is_unresolved(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    (tmp_path / "secret.txt").write_text("a\nb\n", encoding="utf-8")
    edit(acceptance_file(target), "Then: t", "Then: t corrected")
    edit(acceptance_file(target), "modA/core.py:1-2", "../secret.txt:1-2")
    edit(spec_file(target), "**THEN** it behaves", "**THEN** it behaves as corrected")
    rec = check(target)
    assert result_for(rec, "RULE-001").tier == "asserted"
    assert codes_for(rec) == ["W_CITATION_UNRESOLVED"]


def test_citation_ranges_are_checked_one_by_one(tmp_path: Path) -> None:
    root = tmp_path / "src"
    root.mkdir()
    (root / "a.py").write_text("1\n2\n3\n", encoding="utf-8")
    assert unresolved_ranges("`a.py:1-3`", root) == []
    assert unresolved_ranges("`a.py:2`", root) == []
    assert unresolved_ranges("a.py:1-2, a.py:3-4", root) == ["a.py:3-4"]
    assert unresolved_ranges("a.py:3-1", root) == ["a.py:3-1"]
    assert unresolved_ranges("missing.py:1-2", root) == ["missing.py:1-2"]
    assert unresolved_ranges("/etc/hosts:1-2", root) == ["/etc/hosts:1-2"]
    assert unresolved_ranges("somewhere in the code", root) == ["somewhere in the code"]


def test_a_citation_path_with_spaces_resolves(tmp_path: Path) -> None:
    root = tmp_path / "src"
    (root / "Order Entry").mkdir(parents=True)
    (root / "Order Entry" / "Pricing (v2).bas").write_text("x = 1\n" * 12, encoding="utf-8")
    (root / "Main.bas").write_text("y = 2\n" * 3, encoding="utf-8")
    assert unresolved_ranges("`Order Entry/Pricing (v2).bas:3-9`", root) == []
    assert unresolved_ranges("Order Entry/Pricing (v2).bas:3-9, Main.bas:1-2", root) == []
    assert unresolved_ranges("Order Entry/Pricing (v2).bas:3-20", root) == [
        "Order Entry/Pricing (v2).bas:3-20"
    ]
    assert unresolved_ranges("foo.py", root) == ["foo.py"]  # no range: never resolved
    assert citation_ranges("`Order Entry/Pricing (v2).bas:3-9`, `Main.bas:2`", root) == [
        ("Order Entry/Pricing (v2).bas", 3, 9),
        ("Main.bas", 2, 2),
    ]
    assert cited_paths("Order Entry/Pricing (v2).bas:3-9", root) == ["Order Entry/Pricing (v2).bas"]
    # no root to look in (or no such file): the last word, as before paths could hold spaces
    assert citation_ranges("Order Entry/Pricing (v2).bas:3-9") == [("(v2).bas", 3, 9)]
    assert cited_paths("Order Entry/Pricing (v2).bas:3-9", tmp_path / "elsewhere") == ["(v2).bas"]


def test_prose_before_a_citation_is_not_its_path(tmp_path: Path) -> None:
    root = tmp_path / "src"
    root.mkdir()
    for name in ("a.py", "b.py"):
        (root / name).write_text("x\n" * 8, encoding="utf-8")
    assert unresolved_ranges("see a.py:1-3", root) == []
    assert citation_ranges("see a.py:1-3", root) == [("a.py", 1, 3)]
    assert unresolved_ranges("a.py:1-3 and b.py:5-6", root) == []
    assert citation_ranges("a.py:1-3 and b.py:5-6", root) == [("a.py", 1, 3), ("b.py", 5, 6)]
    assert cited_paths("a.py:1-3 and b.py:5-6", root) == ["a.py", "b.py"]
    # without a root the last word is the path: the same answers
    assert citation_ranges("see a.py:1-3") == [("a.py", 1, 3)]
    assert citation_ranges("a.py:1-3 and b.py:5-6") == [("a.py", 1, 3), ("b.py", 5, 6)]
    # a missing file is reported as the range it names, without the prose
    assert unresolved_ranges("see missing.py:1-2", root) == ["missing.py:1-2"]
    assert unresolved_ranges("see a.py:7-12", root) == ["a.py:7-12"]


def test_a_hand_entry_citing_through_prose_and_spaces_resolves(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    (tmp_path / "legacy-src" / "modA" / "Pricing (v2).py").write_text("p\n" * 12, encoding="utf-8")
    key = "derive-setup/h1"
    spec = spec_file(target)
    spec.write_text(spec.read_text(encoding="utf-8") + "\n" + _req(f"Missed ({key})"), encoding="utf-8")
    acc = acceptance_file(target)
    acc.write_text(
        acc.read_text(encoding="utf-8") + "\n" + _entry(key, citation="see modA/Pricing (v2).py:3-9"),
        encoding="utf-8",
    )
    rec = check(target)
    assert (result_for(rec, key).classification, result_for(rec, key).tier) == ("added", "resolved")
    assert codes_for(rec) == []


# ---------------------------------------------------------------------------
# 2.6 the check command


def _invoke_check(*args: str):  # noqa: ANN202
    return CliRunner().invoke(app, ["handoff", "check", *args])


def test_cli_check_on_a_fresh_handoff_is_clean_and_writes_nothing(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    before = (tree(run), tree(target))
    result = _invoke_check(str(target), "--json")
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["runId"] == "run-run-a" and payload["target"] == str(target.resolve())
    assert [(c["change"], c["location"], c["origin"]) for c in payload["changes"]] == [
        ("derive-alpha", "active", "exported"),
        ("derive-setup", "active", "exported"),
    ]
    assert payload["changes"][1]["keys"] == [
        {"key": "RULE-001", "classification": "untouched", "tier": "verified"}
    ]
    assert payload["counts"]["untouched"] == 2 and payload["findings"] == []
    assert (tree(run), tree(target)) == before
    from_run = _invoke_check(str(run), "--json")
    assert json.loads(from_run.output) == payload


def test_cli_check_exits_1_with_findings_and_filters_by_change(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    edit(spec_file(target), "**THEN** it behaves", "**THEN** it behaves differently")
    result = _invoke_check(str(target), "--json")
    assert result.exit_code == 1
    payload = json.loads(result.output)
    assert payload["counts"]["deviation"] == 1
    assert [f["code"] for f in payload["findings"]] == ["W_HANDOFF_DEVIATION_UNBACKED"]

    other = _invoke_check(str(target), "--change", "derive-alpha", "--json")
    assert other.exit_code == 0
    assert [c["change"] for c in json.loads(other.output)["changes"]] == ["derive-alpha"]
    assert _invoke_check(str(target), "--change", "derive-nope").exit_code == 2


def test_cli_check_setup_errors_exit_2(tmp_path: Path) -> None:
    run = make_run(tmp_path, failed=False)
    result = _invoke_check(str(run), "--json")
    assert result.exit_code == 2
    assert json.loads(result.output)["findings"][0]["code"] == "E_CONFIG"


# ---------------------------------------------------------------------------
# 3. parity over the target


def _record(path: Path, verdicts: list[dict]):  # noqa: ANN202
    return CliRunner().invoke(
        app, ["parity", "record", "--stdin", str(path), "--json"], input=json.dumps({"verdicts": verdicts})
    )


def _status(path: Path):  # noqa: ANN202
    result = CliRunner().invoke(app, ["parity", "status", str(path), "--json"])
    return result, json.loads(result.output)


def _verdict(key: str, change: str = "derive-setup", verdict: str = "same", **extra: str) -> dict:
    return {"ruleId": key, "change": change, "verdict": verdict, "runId": "p", "date": "2026-11-06", **extra}


def _correct_rule_001(target: Path) -> None:
    edit(acceptance_file(target), "Then: t", "Then: t corrected")
    edit(spec_file(target), "**THEN** it behaves", "**THEN** it behaves as corrected")


def _add_hand_key(target: Path, key: str = "derive-setup/h1") -> None:
    spec = spec_file(target)
    spec.write_text(spec.read_text(encoding="utf-8") + "\n" + _req(f"Missed ({key})"), encoding="utf-8")
    acc = acceptance_file(target)
    acc.write_text(
        acc.read_text(encoding="utf-8") + "\n" + _entry(key, citation="modA/core.py:2-4"), encoding="utf-8"
    )


def test_a_refuted_rule_takes_no_verdict(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    spec = spec_file(target)
    spec.write_text(spec.read_text(encoding="utf-8").split("### Requirement:")[0], encoding="utf-8")
    acc = acceptance_file(target)
    acc.write_text(acc.read_text(encoding="utf-8").split("## RULE-001")[0], encoding="utf-8")
    result = _record(target, [_verdict("RULE-001")])
    assert result.exit_code == 2
    assert [f["code"] for f in json.loads(result.output)["findings"]] == ["E_PARITY_UNKNOWN"]
    assert not parity_path(run).exists()


def test_an_added_rule_takes_a_verdict(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    _add_hand_key(target)
    result = _record(target, [_verdict("derive-setup/h1")])
    assert result.exit_code == 0, result.output
    (record,) = json.loads(parity_path(run).read_text(encoding="utf-8"))["records"]
    assert (record["ruleId"], record["change"]) == ("derive-setup/h1", "derive-setup")


def test_a_hand_written_port_change_is_reported(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    hand = target / "openspec" / "changes" / "derive-hand"
    write_text_atomic(hand / ".openspec.yaml", "schema: legacy-port\n")
    write_text_atomic(
        hand / "specs" / "cap" / "spec.md",
        "## ADDED Requirements\n\n" + _req("One (derive-hand/h1)") + _req("Two (derive-hand/h2)"),
    )
    write_text_atomic(hand / "tests" / "acceptance.md", _entry("derive-hand/h1") + _entry("derive-hand/h2"))
    result, status = _status(target)
    assert result.exit_code == 1
    hand_status = next(c for c in status["changes"] if c["change"] == "derive-hand")
    assert hand_status["missing"] == ["derive-hand/h1", "derive-hand/h2"]


def test_an_untouched_rule_hashes_the_same_on_both_sides(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    run_side = json.loads(
        (run / "openspec" / "changes" / "derive-setup" / "parity" / "scenarios.json").read_text(
            encoding="utf-8"
        )
    )
    result = CliRunner().invoke(app, ["parity", "prepare", str(target), "--json"])
    assert result.exit_code == 0, result.output
    target_side = json.loads(
        (target / "openspec" / "changes" / "derive-setup" / "parity" / "scenarios.json").read_text(
            encoding="utf-8"
        )
    )
    assert target_side["generatedFrom"] == "tests/acceptance.md"
    assert target_side["scenarios"][0]["hash"] == run_side["scenarios"][0]["hash"]


def test_a_correction_reaches_the_harness_input(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    changes = target / "openspec" / "changes"
    (changes / "archive").mkdir(exist_ok=True)
    (changes / "derive-alpha").rename(changes / "archive" / "2026-11-06-derive-alpha")
    _correct_rule_001(target)
    setup_dir = changes / "derive-setup"
    keep = {rel: h for rel, h in tree(setup_dir).items() if rel != "parity/scenarios.json"}
    archived_before = tree(changes / "archive")
    result = CliRunner().invoke(app, ["parity", "prepare", str(target), "--json"])
    assert result.exit_code == 0, result.output
    scenarios = json.loads((setup_dir / "parity" / "scenarios.json").read_text(encoding="utf-8"))
    (scenario,) = scenarios["scenarios"]
    assert scenario["expected"] == "t corrected"
    assert scenario["hash"] == scenario_hash("g", "w", "t corrected", "", "modA/core.py:1-2")
    assert {rel: h for rel, h in tree(setup_dir).items() if rel != "parity/scenarios.json"} == keep
    assert tree(changes / "archive") == archived_before


def test_a_verdict_keeps_the_hash_it_witnessed(
    tmp_path: Path, fake: FakeOpenSpec, monkeypatch, capsys
) -> None:
    run, target = handed_off(tmp_path)
    harness = target / ".derive-spec" / "parity" / "harness.py"
    output = run_harness(harness, target / "openspec" / "changes" / "derive-setup", monkeypatch, capsys)
    witnessed = json.loads(output)["verdicts"][0]["scenarioHash"]
    _correct_rule_001(target)  # edited between the harness run and the record
    result = CliRunner().invoke(app, ["parity", "record", "--stdin", str(target), "--json"], input=output)
    assert result.exit_code == 1, result.output
    assert [f["code"] for f in json.loads(result.output)["findings"]] == ["W_PARITY_STALE"]
    (record,) = json.loads(parity_path(run).read_text(encoding="utf-8"))["records"]
    assert record["scenarioHash"] == witnessed
    _, status = _status(target)
    assert next(c for c in status["changes"] if c["change"] == "derive-setup")["stale"] == ["RULE-001"]


def test_re_fixing_a_passed_rule_re_opens_it(tmp_path: Path, fake: FakeOpenSpec) -> None:
    from test_parity_ledger import prove_all

    run, target = handed_off(tmp_path)
    assert _record(target, [_verdict("RULE-001"), _verdict("RULE-002", "derive-alpha")]).exit_code == 0
    prove_all(target)  # add-test-first-port-closure: closure needs the ledger too
    result, status = _status(target)
    assert result.exit_code == 0 and status["missing"] == 0
    assert all(c["closed"] for c in status["changes"])
    _correct_rule_001(target)
    result, status = _status(target)
    assert result.exit_code == 1
    assert [(f["code"], f["element"]) for f in status["findings"]][0] == ("W_PARITY_STALE", "RULE-001")
    setup_status = next(c for c in status["changes"] if c["change"] == "derive-setup")
    assert setup_status["covered"] == 0 and setup_status["missing"] == ["RULE-001"]


def test_an_old_verdict_on_an_untouched_rule_stands(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    old = [
        {"ruleId": "RULE-001", "change": "derive-setup", "verdict": "same"},
        {"ruleId": "RULE-002", "change": "derive-alpha", "verdict": "same"},
    ]
    write_text_atomic(parity_path(run), json.dumps({"records": old}))
    edit(
        spec_file(target, "derive-alpha", "cap"), "**THEN** it behaves", "**THEN** it differs"
    )  # a deviation
    _, status = _status(target)
    by_change = {c["change"]: c for c in status["changes"]}
    assert by_change["derive-setup"]["covered"] == 1  # untouched: the hashless verdict counts
    assert by_change["derive-alpha"]["stale"] == ["RULE-002"]  # edited: it no longer does


# ---------------------------------------------------------------------------
# 4. one-shot dispositions


def _set(*args: str):  # noqa: ANN202
    result = CliRunner().invoke(app, ["packet", "set", *args, "--json"])
    return result, json.loads(result.output)


def test_a_deviation_is_backed_in_one_command(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    edit(spec_file(target), "**THEN** it behaves", "**THEN** it behaves differently")
    before = CliRunner().invoke(app, ["handoff", "check", str(target), "--json"])
    assert before.exit_code == 1
    assert [f["code"] for f in json.loads(before.output)["findings"]] == ["W_HANDOFF_DEVIATION_UNBACKED"]

    note = "count via SQL aggregate,  same result"
    result, payload = _set(str(target), "RULE-001", "change", "--note", note)
    assert result.exit_code == 0, result.output
    (entry,) = load_store(run).entries
    assert (entry.ruleId, entry.disposition, entry.note, entry.provenance) == (
        "RULE-001",
        "change",
        note,
        "set",
    )

    after = CliRunner().invoke(app, ["handoff", "check", str(target), "--json"])
    assert after.exit_code == 0 and json.loads(after.output)["findings"] == []


def test_a_hand_key_takes_a_disposition(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    _add_hand_key(target)
    result, _ = _set(str(target), "derive-setup/h1", "skip", "--note", "not ported")
    assert result.exit_code == 0, result.output
    assert [(e.ruleId, e.disposition) for e in load_store(run).entries] == [("derive-setup/h1", "skip")]


def test_a_hand_key_answer_is_not_stale(tmp_path: Path, fake: FakeOpenSpec) -> None:
    """fix-review-findings 8.6: `packet status` knows a handed-off run's reconciled keys."""
    run, target = handed_off(tmp_path)
    _add_hand_key(target)
    result, _ = _set(str(target), "derive-setup/h1", "skip", "--note", "not ported")
    assert result.exit_code == 0, result.output
    back(run, "RULE-099", "keep")  # a key neither the catalog nor the target holds
    status = CliRunner().invoke(app, ["packet", "status", str(run), "--json"])
    assert status.exit_code == 0, status.output
    assert json.loads(status.output)["stale"] == ["RULE-099"]


def test_a_bare_skip_is_refused(tmp_path: Path) -> None:
    run = make_run(tmp_path, failed=False)
    result, payload = _set(str(run), "RULE-001", "skip")
    assert result.exit_code == 2
    assert [(f["code"], f["element"]) for f in payload["findings"]] == [
        ("E_PACKET_NOTE_REQUIRED", "RULE-001")
    ]
    assert load_store(run).entries == []


def test_set_validates_keys_and_vocabulary(tmp_path: Path) -> None:
    run = make_run(tmp_path, failed=False)
    assert _set(str(run), "RULE-099", "keep")[1]["findings"][0]["code"] == "E_PACKET_UNKNOWN"
    assert _set(str(run), "RULE-001", "maybe")[1]["findings"][0]["code"] == "E_PACKET_VOCAB"
    result, _ = _set(str(run), "RULE-001", "keep")
    assert result.exit_code == 0 and load_store(run).entries[0].note == ""


# ---------------------------------------------------------------------------
# 5. the tracker reads the reconciliation


def tracked(tmp_path: Path, *, handoff: bool = True) -> tuple[Path, Path, TrackerConfig]:
    """A run whose system names the legacy root, mined over modA/, optionally handed off."""
    run = make_run(tmp_path, failed=False)
    state_file = run / ".derive-spec" / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8"))
    state["system"] = "legacy-src"
    write_text_atomic(state_file, json.dumps(state))
    legacy = tmp_path / "legacy-src" / "modA"
    legacy.mkdir(parents=True)
    for name in ("core.py", "util.py", "other.py"):
        (legacy / name).write_text("".join(f"line {n}\n" for n in range(1, 41)), encoding="utf-8")
    write_text_atomic(
        run / "analysis" / MODULES_FILENAME,
        json.dumps([{"name": "modA", "files": ["modA/core.py", "modA/util.py", "modA/other.py"]}]),
    )
    target = make_target(tmp_path)
    if handoff:
        outcome = run_handoff(run, target)
        assert outcome.exit_code == 0, [f.render() for f in outcome.findings]
    config = TrackerConfig(
        source_root=tmp_path / "legacy-src", features=[Feature(name="modA", selection=["modA/*"])]
    )
    return run, target, config


def _items(tmp_path: Path, config: TrackerConfig) -> dict[str, TrackerItem]:
    result = build_rollup(config, discover_runs(tmp_path))
    return {item.path: item for item in result.items}


def test_a_stale_verdict_does_not_verify(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target, config = tracked(tmp_path)
    assert _record(target, [_verdict("RULE-001"), _verdict("RULE-002", "derive-alpha")]).exit_code == 0
    items = _items(tmp_path, config)
    assert items["modA/core.py"].rung == "verified"
    assert items["modA/core.py"].keyTiers == {"run-a:RULE-001": "verified"}
    _correct_rule_001(target)
    items = _items(tmp_path, config)
    assert items["modA/core.py"].rung == "proposed"
    assert items["modA/core.py"].parityVerdicts == {}
    assert items["modA/core.py"].keyTiers == {"run-a:RULE-001": "resolved"}
    assert items["modA/util.py"].rung == "verified"


def test_a_mismatched_hash_does_not_verify_a_run_never_handed_off(tmp_path: Path) -> None:
    run, target, config = tracked(tmp_path, handoff=False)
    ctx, _ = load_run(run)
    assert ctx is not None
    prepare(ctx)
    write_text_atomic(
        parity_path(run),
        json.dumps(
            {
                "records": [
                    {
                        "ruleId": "RULE-001",
                        "change": "derive-setup",
                        "verdict": "same",
                        "scenarioHash": "old",
                    },
                    {"ruleId": "RULE-002", "change": "derive-alpha", "verdict": "same"},
                ]
            }
        ),
    )
    items = _items(tmp_path, config)
    assert items["modA/core.py"].rung == "proposed"  # witnessed another scenario
    assert items["modA/util.py"].rung == "verified"  # hashless, never handed off: counts


def test_a_refuted_sole_rule_drops_its_file_back(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target, config = tracked(tmp_path)
    spec = spec_file(target)
    spec.write_text(spec.read_text(encoding="utf-8").split("### Requirement:")[0], encoding="utf-8")
    acc = acceptance_file(target)
    acc.write_text(acc.read_text(encoding="utf-8").split("## RULE-001")[0], encoding="utf-8")
    items = _items(tmp_path, config)
    assert items["modA/core.py"].rung == "mined"
    assert items["modA/core.py"].refutedKeys == ["run-a:RULE-001"]
    assert items["modA/util.py"].rung == "proposed"


def test_an_added_key_covers_an_uncovered_file(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target, config = tracked(tmp_path)
    assert _items(tmp_path, config)["modA/other.py"].rung == "mined"
    key = "derive-setup/h1"
    spec = spec_file(target)
    spec.write_text(spec.read_text(encoding="utf-8") + "\n" + _req(f"Missed ({key})"), encoding="utf-8")
    acc = acceptance_file(target)
    acc.write_text(
        acc.read_text(encoding="utf-8") + "\n" + _entry(key, citation="modA/other.py:3-9"), encoding="utf-8"
    )
    other = _items(tmp_path, config)["modA/other.py"]
    assert other.rung == "proposed" and other.keyTiers == {f"run-a:{key}": "resolved"}
    assert _record(target, [_verdict(key)]).exit_code == 0
    assert _items(tmp_path, config)["modA/other.py"].rung == "verified"


def test_an_added_key_citing_a_path_with_spaces_covers_that_file(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target, config = tracked(tmp_path)
    (tmp_path / "legacy-src" / "modA" / "Pricing (v2).py").write_text("p\n" * 12, encoding="utf-8")
    key = "derive-setup/h1"
    spec = spec_file(target)
    spec.write_text(spec.read_text(encoding="utf-8") + "\n" + _req(f"Missed ({key})"), encoding="utf-8")
    acc = acceptance_file(target)
    acc.write_text(
        acc.read_text(encoding="utf-8") + "\n" + _entry(key, citation="see modA/Pricing (v2).py:3-9"),
        encoding="utf-8",
    )
    pricing = _items(tmp_path, config)["modA/Pricing (v2).py"]
    assert pricing.rung == "proposed" and pricing.keyTiers == {f"run-a:{key}": "resolved"}


def test_a_moved_rule_keeps_its_file(tmp_path: Path, fake: FakeOpenSpec, port_order: str) -> None:
    """8.8 (D24): the tracker's half of the shared rule — a moved key is neither refuted
    nor an added key, whichever change the target lists first."""
    run, target, config = tracked(tmp_path)
    move_rule_001(target)
    core = _items(tmp_path, config)["modA/core.py"]
    assert (core.rung, core.refutedKeys) == ("proposed", [])
    assert core.keyTiers == {"run-a:RULE-001": "resolved"}
    # its entry now cites another file: a derived key is still covered by its catalog citation
    edit(acceptance_file(target, "derive-alpha"), "modA/core.py:1-2", "modA/other.py:1-2")
    items = _items(tmp_path, config)
    assert items["modA/core.py"].rung == "proposed" and items["modA/other.py"].rung == "mined"


def test_the_views_carry_reconciliation_counts(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target, config = tracked(tmp_path)
    changes = target / "openspec" / "changes"
    _correct_rule_001(target)
    _add_hand_key(target)
    (changes / "archive").mkdir(exist_ok=True)
    (changes / "derive-alpha").rename(changes / "archive" / "2026-11-06-derive-alpha")
    home = tmp_path / "tracker"
    result = build_rollup(config, discover_runs(tmp_path))
    first = write_views(home, result)
    status = (home / "STATUS.md").read_text(encoding="utf-8")
    assert "## Reconciliation" in status
    assert "| `run-a` | 1 | 1 | 0 | 0 | 0 | 0 | 1 | 1 |" in status
    data = json.loads((home / "data" / "tracker.json").read_text(encoding="utf-8"))
    run_row = next(r for r in data["runs"] if r["directory"] == "run-a")
    assert run_row["reconciliation"] == {
        "untouched": 1,
        "correction": 1,
        "deviation": 0,
        "evidence-only": 0,
        "omitted": 0,
        "refuted": 0,
        "added": 1,
        "archived": 1,
    }
    snapshot = {p: strip_stamp(p.read_text(encoding="utf-8")) for p in first}
    second = write_views(home, build_rollup(config, discover_runs(tmp_path)))
    assert {p: strip_stamp(p.read_text(encoding="utf-8")) for p in second} == snapshot


def test_watch_sees_a_refutation_in_the_target(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target, config = tracked(tmp_path)
    home = tmp_path / "tracker"
    home.mkdir()

    def refute(_seconds: float) -> None:
        spec = spec_file(target)
        spec.write_text(spec.read_text(encoding="utf-8").split("### Requirement:")[0], encoding="utf-8")
        acc = acceptance_file(target)
        acc.write_text(acc.read_text(encoding="utf-8").split("## RULE-001")[0], encoding="utf-8")

    outcome = watch(home, config, interval=0, sleep=refute, max_passes=2, emit=lambda _line: None)
    assert outcome.rebuilds == 2
    assert "run-a: -1 untouched, +1 refuted" in outcome.lines[-1]


# ---------------------------------------------------------------------------
# fix-review-findings 8.5: an unreadable store (D15)

BAD_STORE = '{"entries": [{"ruleId": "RULE-001", "disposition": "Keep"}]}'


def _bad_store(run: Path) -> str:
    store_path(run).parent.mkdir(parents=True, exist_ok=True)
    store_path(run).write_text(BAD_STORE, encoding="utf-8")
    return BAD_STORE


def _store_refusal(result) -> None:  # noqa: ANN001
    assert result.exit_code == 2, result.output
    assert any(
        f["code"] == "E_CONFIG" and "dispositions.json" in f["message"]
        for f in json.loads(result.output)["findings"]
    ), result.output


def test_the_reconciled_readers_refuse_an_unreadable_store(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    _bad_store(run)
    cli = CliRunner()
    for args in (
        ["handoff", "check", str(target)],
        ["parity", "status", str(target)],
        ["packet", "set", str(target), "RULE-001", "keep"],
    ):
        _store_refusal(cli.invoke(app, [*args, "--json"]))
    _store_refusal(_record(target, [_verdict("RULE-001")]))
    assert store_path(run).read_text(encoding="utf-8") == BAD_STORE
    assert not parity_path(run).exists()


def test_parity_record_refuses_an_unreadable_store(tmp_path: Path) -> None:
    run, _target, _config = tracked(tmp_path, handoff=False)
    ctx, _ = load_run(run)
    assert ctx is not None
    prepare(ctx)
    _bad_store(run)
    _store_refusal(_record(run, [_verdict("RULE-001")]))
    assert not parity_path(run).exists()


@pytest.mark.parametrize("handoff", [False, True])
def test_the_tracker_joins_nothing_from_an_unreadable_store(
    tmp_path: Path, fake: FakeOpenSpec, handoff: bool
) -> None:
    run, _target, config = tracked(tmp_path, handoff=handoff)
    _bad_store(run)
    result = build_rollup(config, discover_runs(tmp_path))
    assert any(
        f.code == "W_TRACKER_RUN_SKIPPED" and "dispositions.json" in f.message for f in result.health
    ), [f.render() for f in result.health]
    core = {item.path: item for item in result.items}["modA/core.py"]
    assert core.dispositions == {} and core.rung == "proposed"


# ---------------------------------------------------------------------------
# fix-review-findings 10.1: a deleted export (D24)


def test_a_deleted_export_is_removed_and_its_keys_refuted(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target, config = tracked(tmp_path)
    shutil.rmtree(target / "openspec" / "changes" / "derive-alpha")
    result = _invoke_check(str(target), "--json")
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    alpha = next(c for c in payload["changes"] if c["change"] == "derive-alpha")
    assert (alpha["location"], alpha["origin"]) == ("removed", "exported")
    assert alpha["keys"] == [{"key": "RULE-002", "classification": "refuted", "tier": None}]
    assert payload["counts"]["refuted"] == 1 and payload["counts"]["untouched"] == 1
    judged = {(change.change_id, key): judgment for change, key, _result, judgment in check(run).judged()}
    assert judged == {("derive-setup", "RULE-001"): "untouched", ("derive-alpha", "RULE-002"): "refuted"}
    # the tracker drops RULE-002's file back; parity neither asks for it nor recreates the change
    items = _items(tmp_path, config)
    assert (items["modA/util.py"].rung, items["modA/util.py"].refutedKeys) == ("mined", ["run-a:RULE-002"])
    assert items["modA/core.py"].rung == "proposed"
    _, status = _status(target)
    assert [c["change"] for c in status["changes"]] == ["derive-setup"]
    prepared = CliRunner().invoke(app, ["parity", "prepare", str(target), "--json"])
    assert prepared.exit_code == 0, prepared.output
    assert not (target / "openspec" / "changes" / "derive-alpha").exists()


def test_a_deleted_adopted_change_is_removed_too(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    record = load_record(run)
    assert record is not None
    record.exports[1].adopted = True  # derive-alpha, as if a hand copy had been adopted
    write_text_atomic(record_path(run), record.model_dump_json(indent=1))
    shutil.rmtree(target / "openspec" / "changes" / "derive-alpha")
    alpha = next(c for c in check(target).changes if c.change_id == "derive-alpha")
    assert (alpha.location, alpha.origin) == ("removed", "adopted")
    assert alpha.keys["RULE-002"].classification == "refuted"


def test_an_archived_export_is_not_removed(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    changes = target / "openspec" / "changes"
    (changes / "archive").mkdir(exist_ok=True)
    (changes / "derive-alpha").rename(changes / "archive" / "2026-11-08-derive-alpha")
    assert [(c.change_id, c.location) for c in check(target).changes] == [
        ("derive-setup", "active"),
        ("derive-alpha", "archived"),
    ]


def test_a_deleted_export_whose_key_moved_is_not_refuted(
    tmp_path: Path, fake: FakeOpenSpec, port_order: str
) -> None:
    """RULE-001 moved into derive-alpha, then derive-setup deleted: moved, not refuted
    where it left and not added by hand where it arrived."""
    run, target, config = tracked(tmp_path)
    move_rule_001(target)
    shutil.rmtree(target / "openspec" / "changes" / "derive-setup")
    rec = check(run)
    setup = next(c for c in rec.changes if c.change_id == "derive-setup")
    assert setup.location == "removed" and setup.keys["RULE-001"].derived
    judged = {(change.change_id, key): judgment for change, key, _result, judgment in rec.judged()}
    assert judged == {
        ("derive-alpha", "RULE-001"): "moved",
        ("derive-alpha", "RULE-002"): "untouched",
        ("derive-setup", "RULE-001"): "moved",
    }
    core = _items(tmp_path, config)["modA/core.py"]
    assert (core.rung, core.refutedKeys) == ("proposed", [])


# ---------------------------------------------------------------------------
# fix-review-findings 10.2: fenced code is not structure

FENCED_ENTRY = """## derive-x/h1 — Seeded admin can log in

Given: the seed below has run
```sh
# create the admin user
./manage.py createsuperuser --noinput
## RULE-099 — not an entry
Then: not a label
```
When: the admin logs in
Then: a token is returned
Edge cases: none
Citation: `conduit/user/views.py:10-20`
"""

FENCED_SPEC = """## ADDED Requirements

### Requirement: Create article (RULE-005)
The system SHALL create an article from this payload:

```yaml
---
title: x
```

~~~
### Requirement: Not a requirement (RULE-006)
# not a heading
~~~

#### Scenario: Created
- **WHEN** a valid payload is posted
- **THEN** the system responds 201
"""


def test_a_fenced_heading_does_not_end_an_entry() -> None:
    (entry,) = read_entries(FENCED_ENTRY)
    assert entry.key == "derive-x/h1"
    assert (entry.when, entry.then, entry.edge) == ("the admin logs in", "a token is returned", "none")
    assert entry.citation == "`conduit/user/views.py:10-20`"
    assert "# create the admin user" in entry.given and "Then: not a label" in entry.given


def test_a_fenced_break_does_not_end_a_requirement() -> None:
    (requirement,) = read_requirements(FENCED_SPEC)
    assert requirement.keys == ("RULE-005",)
    assert requirement.text.endswith("**THEN** the system responds 201")
    edited = FENCED_SPEC.replace("responds 201", "responds 200")
    assert read_requirements(edited)[0].text != requirement.text


def test_a_backtick_run_inside_a_line_is_not_a_fence() -> None:
    spec = _req("One (RULE-001)").replace("The system SHALL behave.", "```inline``` code") + _req(
        "Two (RULE-002)"
    )
    assert [r.keys for r in read_requirements(spec)] == [("RULE-001",), ("RULE-002",)]


# ---------------------------------------------------------------------------
# fix-review-findings 10.3: target files that are not UTF-8


def test_a_latin_1_byte_in_a_target_file_is_read_with_replacement(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target, config = tracked(tmp_path)
    meta = target / "openspec" / "changes" / "derive-setup" / ".openspec.yaml"
    for path in (spec_file(target), acceptance_file(target), meta):
        path.write_bytes(path.read_bytes() + "\n# Caf\xe9 note\n".encode("latin-1"))
    rollup = build_rollup(config, discover_runs(tmp_path))
    assert not [f for f in rollup.health if f.code == "W_TRACKER_RUN_SKIPPED"]
    (tracked_run,) = [r for r in rollup.runs if r.directory == run]
    assert tracked_run.reconciliation is not None and tracked_run.reconciliation["untouched"] == 2
    result = _invoke_check(str(target), "--json")
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["counts"]["untouched"] == 2
    result, payload = _set(str(target), "RULE-001", "keep")
    assert result.exit_code == 0, payload


# ---------------------------------------------------------------------------
# fix-review-findings 11.5: a placeholder seed for a port change without one (D18)


def _hand_change(target: Path) -> Path:
    hand = target / "openspec" / "changes" / "derive-hand"
    write_text_atomic(hand / ".openspec.yaml", "schema: legacy-port\n")
    write_text_atomic(
        hand / "specs" / "cap" / "spec.md", "## ADDED Requirements\n\n" + _req("One (derive-hand/h1)")
    )
    write_text_atomic(hand / "tests" / "acceptance.md", _entry("derive-hand/h1", citation="modA/core.py:1-3"))
    return hand


def test_a_hand_written_port_change_becomes_runnable(
    tmp_path: Path, fake: FakeOpenSpec, monkeypatch, capsys
) -> None:
    _run, target = handed_off(tmp_path)
    hand = _hand_change(target)
    exported_seed = target / "openspec" / "changes" / "derive-setup" / "parity" / "seed.sql"
    before = exported_seed.read_bytes()
    result = CliRunner().invoke(app, ["parity", "prepare", str(target), "--json"])
    assert result.exit_code == 0, result.output
    seed = hand / "parity" / "seed.sql"
    assert seed.read_text(encoding="utf-8") == (
        "-- ds2: no data objects recorded for derive-hand; add seed rows by hand\n"
    )
    assert str(seed) in json.loads(result.output)["written"]
    assert exported_seed.read_bytes() == before  # an existing seed is never replaced
    output = run_harness(target / ".derive-spec" / "parity" / "harness.py", hand, monkeypatch, capsys)
    assert [v["ruleId"] for v in json.loads(output)["verdicts"]] == ["derive-hand/h1"]
    seed.write_text("-- rows by hand\nINSERT INTO T VALUES (1);\n", encoding="utf-8")
    edited = seed.read_bytes()
    assert CliRunner().invoke(app, ["parity", "prepare", str(target), "--json"]).exit_code == 0
    assert seed.read_bytes() == edited  # the placeholder, once filled in, is the operator's


# ---------------------------------------------------------------------------
# fix-review-findings 11.6: an unreadable verdict store (D15)


@pytest.mark.parametrize("handoff", [False, True])
def test_the_tracker_joins_no_verdicts_from_an_unreadable_store(
    tmp_path: Path, fake: FakeOpenSpec, handoff: bool
) -> None:
    run, _target, config = tracked(tmp_path, handoff=handoff)
    parity_path(run).write_text(
        '{"records": [{"ruleId": "RULE-001", "change": "derive-setup", "verdict": "Same"}]}'
    )
    result = build_rollup(config, discover_runs(tmp_path))
    assert any(f.code == "W_TRACKER_RUN_SKIPPED" and "parity.json" in f.message for f in result.health), [
        f.render() for f in result.health
    ]
    core = {item.path: item for item in result.items}["modA/core.py"]
    assert core.parityVerdicts == {}


# ---------------------------------------------------------------------------
# fix-review-findings 11.7: handed-off status reports key errors


def test_an_entry_deleted_while_its_requirement_stays(tmp_path: Path, fake: FakeOpenSpec) -> None:
    _run, target = handed_off(tmp_path)
    acc = acceptance_file(target)
    acc.write_text(acc.read_text(encoding="utf-8").partition("## RULE-001")[0], encoding="utf-8")
    result, status = _status(target)
    assert result.exit_code == 1, result.output
    setup_change = next(c for c in status["changes"] if c["change"] == "derive-setup")
    assert (setup_change["rules"], setup_change["covered"], setup_change["missing"]) == (1, 0, ["RULE-001"])
    (key_error,) = [f for f in status["findings"] if f["code"] == "E_HANDOFF_KEY"]
    assert "derive-setup" in key_error["message"] and key_error["element"] == "RULE-001"
    assert status["missing"] == 2  # RULE-001 here, and derive-alpha's RULE-002 (no verdict yet)


# ---------------------------------------------------------------------------
# legacy lines (add-legacy-reference-in-specs D4, D5, D9)


def _legacy(key: str = "RULE-001", cited: str = "modA/core.py:1-2", anchor: str = "") -> str:
    return f"**Legacy**: {key} — `{cited}`" + (f" in `{anchor}`" if anchor else "")


def add_line(path: Path, line: str) -> None:
    edit(path, "\n#### Scenario:", f"\n{line}\n\n#### Scenario:")


def handed_off_with_lines(tmp_path: Path) -> tuple[Path, Path]:
    """`handed_off`, with each run spec carrying ds2's line before the handoff (a run
    drafted after this change)."""
    run = make_run(tmp_path, failed=False)
    add_line(spec_file(run), _legacy())
    add_line(spec_file(run, "derive-alpha", "cap"), _legacy("RULE-002", "modA/util.py:1-2"))
    legacy = tmp_path / "legacy-src" / "modA"
    legacy.mkdir(parents=True)
    for name in ("core.py", "util.py"):
        (legacy / name).write_text("".join(f"line {n}\n" for n in range(1, 41)), encoding="utf-8")
    target = make_target(tmp_path)
    outcome = run_handoff(run, target)
    assert outcome.exit_code == 0, [f.render() for f in outcome.findings]
    return run, target


def _cli_check(target: Path) -> tuple[int, list[dict]]:
    result = CliRunner().invoke(app, ["handoff", "check", str(target), "--json"])
    return result.exit_code, json.loads(result.output)["findings"]


def test_legacy_lines_are_read_outside_the_compared_text() -> None:
    from conftest import sample_card

    from derive_spec_v2.spec_grammar import stamp

    cards = {
        "RULE-017": sample_card(source="conduit/articles/views.py:40-52", anchor="update_article"),
        "RULE-039": sample_card(source="conduit/articles/models.py:20-24"),
    }
    stamped = stamp(DRAFTED_SPEC, cards)
    assert stamped.count("**Legacy**:") == 3
    plain, lined = read_requirements(DRAFTED_SPEC), read_requirements(stamped)
    assert [(b.name, b.text, b.scenarios) for b in lined] == [(b.name, b.text, b.scenarios) for b in plain]
    assert [[(ref.key, ref.ranges, ref.anchor) for ref in b.legacy] for b in lined] == [
        [
            ("RULE-017", ("conduit/articles/views.py:40-52",), "update_article"),
            ("RULE-039", ("conduit/articles/models.py:20-24",), ""),
        ],
        [("RULE-039", ("conduit/articles/models.py:20-24",), "")],
    ]
    assert all(b.legacy == () for b in plain)


def test_adding_legacy_lines_in_a_target_leaves_every_key_untouched(
    tmp_path: Path, fake: FakeOpenSpec
) -> None:
    run, target = handed_off(tmp_path)
    add_line(spec_file(target), _legacy())
    add_line(spec_file(target, "derive-alpha", "cap"), _legacy("RULE-002", "modA/util.py:1-2", "util_fn"))
    rec = check(target)
    for key, change in (("RULE-001", "derive-setup"), ("RULE-002", "derive-alpha")):
        result = result_for(rec, key, change)
        assert (result.classification, result.tier) == ("untouched", "verified")
    assert rec.findings == []
    assert _cli_check(target) == (0, [])


def test_editing_only_a_legacy_line_is_untouched(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off_with_lines(tmp_path)
    assert codes_for(check(target)) == []
    edit(spec_file(target), "`modA/core.py:1-2`", "`modA/core.py:3-9`")
    rec = check(target)
    assert (result_for(rec, "RULE-001").classification, result_for(rec, "RULE-001").tier) == (
        "untouched",
        "verified",
    )
    assert codes_for(rec) == ["W_SPEC_CITATION_DRIFT"]  # the line now disagrees with its entry
    edit(spec_file(target), _legacy(cited="modA/core.py:3-9") + "\n\n", "")  # removed altogether
    rec = check(target)
    assert result_for(rec, "RULE-001").classification == "untouched" and rec.findings == []


def test_ledger_rows_ignore_legacy_lines(tmp_path: Path, fake: FakeOpenSpec) -> None:
    from derive_spec_v2.parity.ledger import parse_ledger

    run, target = handed_off(tmp_path)

    def rows() -> list:
        result = CliRunner().invoke(app, ["parity", "prepare", str(target), "--json"])
        assert result.exit_code in (0, 1), result.output
        plans = sorted((target / "openspec" / "changes").glob("*/tests/test-plan.md"))
        assert plans
        return [parse_ledger(plan.read_text(encoding="utf-8")) for plan in plans]

    before = rows()
    add_line(spec_file(target), _legacy())
    add_line(spec_file(target, "derive-alpha", "cap"), _legacy("RULE-002", "modA/util.py:1-2"))
    assert rows() == before


def test_fixed_evidence_leaves_the_legacy_line_behind(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off_with_lines(tmp_path)
    edit(acceptance_file(target), "Citation: `modA/core.py:1-2`", "Citation: `modA/core.py:3-9`")
    rec = check(target)
    assert result_for(rec, "RULE-001").classification == "evidence-only"
    code, findings = _cli_check(target)
    assert code == 1
    assert [(f["code"], f["element"]) for f in findings] == [("W_SPEC_CITATION_DRIFT", "RULE-001")]
    message = findings[0]["message"]
    assert "derive-setup" in message and "modA/core.py:1-2" in message and "modA/core.py:3-9" in message


@pytest.mark.parametrize(
    ("line", "named"),
    [(_legacy("RULE-099"), "RULE-099"), ("**Legacy**: see `modA/core.py:1-2`", "no key")],
)
def test_a_legacy_line_under_the_wrong_requirement_drifts(
    tmp_path: Path, fake: FakeOpenSpec, line: str, named: str
) -> None:
    run, target = handed_off(tmp_path)
    add_line(spec_file(target), line)
    code, findings = _cli_check(target)
    assert code == 1
    assert [f["code"] for f in findings] == ["W_SPEC_CITATION_DRIFT"]
    assert "derive-setup" in findings[0]["message"] and named in findings[0]["message"]
    assert result_for(check(target), "RULE-001").classification == "untouched"


def test_specs_without_legacy_lines_stay_quiet(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    edit(acceptance_file(target), "Citation: `modA/core.py:1-2`", "Citation: `modA/core.py:3-9`")
    assert "W_SPEC_CITATION_DRIFT" not in codes_for(check(target))


def test_an_anchor_difference_is_not_drift(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    edit(
        acceptance_file(target),
        "Citation: `modA/core.py:1-2`",
        "Citation: `modA/core.py:1-2`\nAnchor: core_fn",
    )
    add_line(spec_file(target), _legacy(anchor="another_fn"))
    rec = check(target)
    assert "W_SPEC_CITATION_DRIFT" not in codes_for(rec)


def test_a_legacy_line_whose_key_has_no_entry_is_only_a_key_error(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    add_line(spec_file(target), _legacy())
    acc = acceptance_file(target)
    acc.write_text(acc.read_text(encoding="utf-8").split("## RULE-001")[0], encoding="utf-8")
    assert codes_for(check(target)) == ["E_HANDOFF_KEY"]


def test_a_legacy_line_with_other_sightings_matches_its_entry(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    edit(
        acceptance_file(target),
        "Citation: `modA/core.py:1-2`",
        "Citation: `modA/core.py:1-2`\nAlso cited: `modA/util.py:5-6`; `modA/core.py:1-2`",
    )
    add_line(spec_file(target), "**Legacy**: RULE-001 — `modA/core.py:1-2`; also cited `modA/util.py:5-6`")
    assert codes_for(check(target)) == []
    edit(spec_file(target), "; also cited `modA/util.py:5-6`", "")
    assert codes_for(check(target)) == ["W_SPEC_CITATION_DRIFT"]


# D9: a citation-only fix is not a stale spec


def test_a_citation_only_fix_is_not_a_stale_spec(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off_with_lines(tmp_path)
    edit(acceptance_file(target), "Citation: `modA/core.py:1-2`", "Citation: `modA/core.py:3-9`")
    edit(spec_file(target), "`modA/core.py:1-2`", "`modA/core.py:3-9`")
    rec = check(target)
    key = result_for(rec, "RULE-001")
    assert (key.classification, key.tier, key.resolved_at) == ("evidence-only", "resolved", "tree")
    assert rec.findings == []
    assert _cli_check(target) == (0, [])


def test_a_citation_only_fix_without_legacy_lines_is_quiet(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    edit(acceptance_file(target), "Citation: `modA/core.py:1-2`", "Citation: `modA/core.py:3-9`")
    rec = check(target)
    assert result_for(rec, "RULE-001").classification == "evidence-only"
    assert rec.findings == []


def test_a_citation_fix_with_a_changed_scenario_still_warns(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    edit(acceptance_file(target), "Citation: `modA/core.py:1-2`", "Citation: `modA/core.py:3-9`")
    edit(acceptance_file(target), "Then: t", "Then: t corrected")
    rec = check(target)
    assert result_for(rec, "RULE-001").classification == "evidence-only"
    assert codes_for(rec) == ["W_HANDOFF_SPEC_STALE"]


def test_a_citation_only_fix_still_makes_the_verdict_stale(tmp_path: Path, fake: FakeOpenSpec) -> None:
    from derive_spec_v2.reconcile import verdict_is_current

    run, target = handed_off(tmp_path)
    before = result_for(check(target), "RULE-001").scenario
    assert _record(target, [_verdict("RULE-001", scenarioHash=before["hash"])]).exit_code == 0
    edit(acceptance_file(target), "Citation: `modA/core.py:1-2`", "Citation: `modA/core.py:3-9`")
    after = result_for(check(target), "RULE-001")
    assert not verdict_is_current(
        before["hash"], after.scenario["hash"], handed_off=True, classification=after.classification
    )
    result, status = _status(target)
    assert ("W_PARITY_STALE", "RULE-001") in [(f["code"], f["element"]) for f in status["findings"]]
