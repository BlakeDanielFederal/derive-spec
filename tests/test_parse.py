"""JSON extraction from model replies and schema validation."""

from __future__ import annotations

import json

from derive_spec_v2.findings import CODES
from derive_spec_v2.models.grouping import GroupingsChunk
from derive_spec_v2.models.rules import ConsolidateGroups, ExtractorResult
from derive_spec_v2.runner.parse import extract_json, parse_reply, validate_payload


def test_whole_text_json() -> None:
    payload, reason = extract_json('{"rules": []}')
    assert payload == {"rules": []} and reason == ""


def test_fenced_json_block_last_wins() -> None:
    text = 'Here is my answer:\n```json\n{"a": 1}\n```\nwait, better:\n```json\n{"a": 2}\n```'
    payload, _ = extract_json(text)
    assert payload == {"a": 2}


def test_json_with_prose_around() -> None:
    text = 'Sure! {"rules": [{"name": "x"}], "confidence": "High"} hope that helps'
    payload, _ = extract_json(text)
    assert payload["rules"][0]["name"] == "x"


def test_strings_with_braces_do_not_confuse_the_scanner() -> None:
    text = '{"given": "a {fake} brace", "when": "curly } inside", "then": "ok"}'
    payload, _ = extract_json("prose " + text + " trailing")
    assert payload["given"] == "a {fake} brace"


def test_jsonl_last_line() -> None:
    text = '{"type": "start"}\n{"type": "result", "rules": []}\n'
    payload, _ = extract_json(text)
    assert payload["type"] == "result"


def test_truncated_json_is_none() -> None:
    payload, reason = extract_json('{"rules": [')
    assert payload is None and reason


def test_empty_reply() -> None:
    assert extract_json("")[0] is None
    assert extract_json("   \n  ")[0] is None


def test_validate_against_schema() -> None:
    model, findings = validate_payload(
        {"rules": [], "coveredAreas": [], "injectionSuspects": []}, ExtractorResult, element="x"
    )
    assert not findings and isinstance(model, ExtractorResult)


def test_validate_collects_field_findings() -> None:
    model, findings = validate_payload({"rules": [{"name": "x"}]}, ExtractorResult, element="shard:1")
    assert model is None
    assert findings and all(f.code == "E_SCHEMA" for f in findings)
    assert "E_SCHEMA" in CODES
    rendered = findings[0].render()
    assert "shard:1" in rendered


def test_parse_reply_rejects_non_object_without_schema() -> None:
    payload, findings = parse_reply("[1, 2, 3]", None)
    assert payload is None and findings[0].code == "E_SCHEMA"


# -- candidate order (D6): whole text, fenced blocks, JSONL of objects, balanced spans ----

_PRETTY = """Here is what I found:
{
  "rules": [],
  "coveredAreas": [
    "PAYROLL.cbl"
  ],
  "injectionSuspects": [
    "none seen"
  ]
}"""

_GROUP = {"name": "Pay", "slug": "pay", "capability": "payroll/pay", "ruleIds": ["RULE-001", "RULE-002"]}


def test_prose_before_a_pretty_printed_object_is_that_object() -> None:
    payload, findings = parse_reply(_PRETTY, ExtractorResult)
    assert not findings and isinstance(payload, ExtractorResult)
    assert payload.coveredAreas == ["PAYROLL.cbl"] and payload.injectionSuspects == ["none seen"]
    assert extract_json(_PRETTY)[0] != "none seen"


def test_a_bracketed_number_in_the_prose_is_not_the_reply() -> None:
    text = "I found [2] groups:\n" + json.dumps({"groups": [_GROUP]})
    payload, findings = parse_reply(text, GroupingsChunk)
    assert not findings and isinstance(payload, GroupingsChunk) and payload.groups[0].slug == "pay"
    consolidate = 'I found [2] groups:\n{"groups": [{"keep": 1, "merge": [2]}]}'
    merged, findings = parse_reply(consolidate, ConsolidateGroups)
    assert not findings and isinstance(merged, ConsolidateGroups) and merged.groups[0].merge == [2]


def test_a_fenced_reply_still_parses_against_its_schema() -> None:
    text = 'Sure:\n```json\n{"rules": [], "coveredAreas": ["a.py"]}\n```\nDone.'
    payload, findings = parse_reply(text, ExtractorResult)
    assert not findings and isinstance(payload, ExtractorResult) and payload.coveredAreas == ["a.py"]


def test_lines_that_are_not_all_objects_are_not_jsonl() -> None:
    text = '{"rules": [], "coveredAreas": ["b.py"]}\n"a trailing JSON string"\n'
    payload, findings = parse_reply(text, ExtractorResult)
    assert not findings and isinstance(payload, ExtractorResult) and payload.coveredAreas == ["b.py"]


def test_an_object_nested_in_a_wrapper_is_not_a_separate_reply() -> None:
    wrapped = json.dumps({"result": {"rules": []}})
    for text in (wrapped, "Here you go: " + wrapped):
        payload, findings = parse_reply(text, ExtractorResult)
        assert payload is None and findings and findings[0].code == "E_SCHEMA"
        assert "rules" in findings[0].message  # the object's own error, not "not valid JSON"


def test_the_longer_answer_wins_over_an_echoed_example() -> None:
    answer = json.dumps({"rules": [], "coveredAreas": ["c.py", "d.py"], "injectionSuspects": []})
    text = f'{answer}\nFor reference, the shape was {{"rules": []}}'
    payload, _ = parse_reply(text, ExtractorResult)
    assert isinstance(payload, ExtractorResult) and payload.coveredAreas == ["c.py", "d.py"]


def test_no_json_at_all_reports_not_valid_json() -> None:
    payload, findings = parse_reply("I could not find any rules, sorry.", ExtractorResult)
    assert payload is None and "not valid JSON" in findings[0].message


def test_prose_and_a_pretty_object_validate_on_the_first_attempt(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from conftest import StubRunner, make_call

    from derive_spec_v2.budgets import Budgets
    from derive_spec_v2.config import BudgetsConfig
    from derive_spec_v2.runner import run_keyed
    from derive_spec_v2.state import Journal

    stub = StubRunner({"t": lambda call: _PRETTY})
    call = make_call(tmp_path, template="t", schema_model=ExtractorResult)
    payload, findings = run_keyed(
        stub, call, journal=Journal(tmp_path / "j.jsonl"), budgets=Budgets(BudgetsConfig())
    )
    assert isinstance(payload, ExtractorResult) and not findings and len(stub.calls) == 1
