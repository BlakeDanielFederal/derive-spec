"""Extract and validate JSON from a model reply.

The path of last resort works on every runner. A reply's candidates, in order
(D6), and the FIRST one that validates wins:

1. the whole text;
2. each fenced code block, last first (models show attempts before the answer);
3. the last line, when every non-empty line is a JSON object (a JSONL stream);
4. the balanced object or array at each ``{`` / ``[``, longest first — so a
   bracketed number in the prose (``I found [2] groups:``) never beats the
   object, and a pretty-printed object is never read line by line.

A span that parses is one value: the objects nested inside it are never
candidates of their own (``{"result": {"rules": [...]}}`` is a wrapped reply, not
a rules object). When nothing validates, the first JSON candidate's validation
errors are reported (or "not valid JSON" when no candidate parsed). Structured
CLI modes (``--output-format json`` envelopes) pre-extract the reply before this
sees it.

Every candidate is scrubbed before validation: a lone UTF-16 surrogate (``"\\ud83d"``,
half an emoji — JSON accepts the escape, UTF-8 cannot encode it) becomes U+FFFD, so
no file a validated reply reaches (journal, checkpoint, rendered cards) can fail to
encode it.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from typing import Any

from pydantic import BaseModel, ValidationError

from derive_spec_v2.findings import Finding, error

_UNPARSED = object()


def extract_json(text: str) -> tuple[Any | None, str]:
    """The first JSON candidate of a reply, schema aside; returns (payload | None, reason)."""
    if not text or not text.strip():
        return None, "empty reply"
    for value in _candidates(text):
        return value, ""
    return None, "no valid JSON found in the reply"


def _candidates(text: str) -> Iterator[Any]:
    """Every JSON value the reply might be, in preference order, each raw text once."""
    stripped = text.strip()
    seen: set[str] = set()

    def load(raw: str) -> Any:
        raw = raw.strip()
        if not raw or raw in seen:
            return _UNPARSED
        seen.add(raw)
        try:
            return json.loads(raw)
        except ValueError:
            return _UNPARSED

    for raw in [stripped, *reversed(_fenced_blocks(stripped)), _jsonl_last(stripped)]:
        value = load(raw)
        if value is not _UNPARSED:
            yield value
    for raw, value in sorted(_balanced_values(stripped), key=lambda pair: len(pair[0]), reverse=True):
        if raw not in seen:
            seen.add(raw)
            yield value


def _fenced_blocks(text: str) -> list[str]:
    blocks: list[str] = []
    current: list[str] = []
    inside = False
    for line in text.splitlines():
        if not inside and line.strip().startswith("```"):
            inside = True
            current = []
        elif inside and line.strip() == "```":
            inside = False
            blocks.append("\n".join(current))
        elif inside:
            current.append(line)
    return blocks


def _jsonl_last(text: str) -> str:
    """The last line of a JSONL stream — only when EVERY non-empty line is an object."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines:
        try:
            if not isinstance(json.loads(line), dict):
                return ""
        except ValueError:
            return ""
    return lines[-1] if lines else ""


def _balanced_values(text: str) -> list[tuple[str, Any]]:
    """(raw, value) for the balanced object/array at every opener that parses.

    A span that parses is skipped as a whole: what is nested inside it belongs to
    that value. A span that does not parse is not skipped, so a parsable object
    nested in a malformed one is still found."""
    found: list[tuple[str, Any]] = []
    index = 0
    while index < len(text):
        if text[index] not in "{[":
            index += 1
            continue
        end = _balanced_end(text, index)
        if end is not None:
            raw = text[index : end + 1]
            try:
                found.append((raw, json.loads(raw)))
            except ValueError:
                pass
            else:
                index = end + 1
                continue
        index += 1
    return found


def _balanced_end(text: str, start: int) -> int | None:
    """The index closing the object/array opened at ``start``, respecting strings."""
    opener = text[start]
    closer = "}" if opener == "{" else "]"
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == opener:
            depth += 1
        elif char == closer:
            depth -= 1
            if depth == 0:
                return index
    return None


def validate_payload(
    payload: Any, schema_model: type[BaseModel] | None, *, element: str = ""
) -> tuple[BaseModel | dict[str, Any] | None, list[Finding]]:
    """Validate an extracted payload against the call's schema (if any)."""
    if payload is None:
        return None, [error("E_SCHEMA", "no JSON payload to validate", element=element)]
    if schema_model is None:
        if not isinstance(payload, dict):
            detail = f"expected a JSON object, got {type(payload).__name__}"
            return None, [error("E_SCHEMA", detail, element=element)]
        return payload, []
    try:
        return schema_model.model_validate(payload), []
    except ValidationError as exc:
        findings = [
            error("E_SCHEMA", f"{'/'.join(str(loc) for loc in err['loc'])}: {err['msg']}", element=element)
            for err in exc.errors()
        ]
        return None, findings


_LONE_SURROGATE = re.compile("[\ud800-\udfff]")


def _scrub(value: Any) -> Any:
    """Replace lone surrogates in every string (keys included) with U+FFFD."""
    if isinstance(value, str):
        return _LONE_SURROGATE.sub("\ufffd", value)
    if isinstance(value, list):
        return [_scrub(item) for item in value]
    if isinstance(value, dict):
        return {_scrub(key): _scrub(item) for key, item in value.items()}
    return value


def parse_reply(
    text: str, schema_model: type[BaseModel] | None, *, element: str = ""
) -> tuple[BaseModel | dict[str, Any] | None, list[Finding]]:
    """The first candidate (see the module docstring) that validates against the schema."""
    first_failure: list[Finding] | None = None
    for value in _candidates(text):
        payload, findings = validate_payload(_scrub(value), schema_model, element=element)
        if payload is not None:
            return payload, []
        if first_failure is None:
            first_failure = findings
    if first_failure is not None:
        return None, first_failure
    reason = "empty reply" if not text.strip() else "no valid JSON found in the reply"
    return None, [error("E_SCHEMA", f"reply is not valid JSON: {reason}", element=element)]
