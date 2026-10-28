"""JSON extraction from model replies and schema validation."""

from __future__ import annotations

from derive_spec_v2.findings import CODES
from derive_spec_v2.models.rules import ExtractorResult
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
