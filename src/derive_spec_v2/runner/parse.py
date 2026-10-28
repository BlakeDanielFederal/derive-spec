"""Extract and validate JSON from a model reply.

The path of last resort works on every runner: fenced blocks, the first
balanced object, or the last parsable JSONL line. Structured CLI modes
(``--output-format json`` envelopes) pre-extract the reply before this sees it;
schema-structured flags (``claude --json-schema``) are an optimization no stage
depends on.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, ValidationError

from derive_spec_v2.findings import Finding, error


def extract_json(text: str) -> tuple[Any | None, str]:
    """Best-effort JSON extraction; returns (payload | None, reason)."""
    if not text or not text.strip():
        return None, "empty reply"
    stripped = text.strip()
    try:
        return json.loads(stripped), ""
    except ValueError:
        pass
    # fenced blocks, last one first (models often show attempts before the answer)
    for block in reversed(list(_fenced_blocks(stripped))):
        try:
            return json.loads(block), ""
        except ValueError:
            continue
    # JSONL streams (a runner emitting one event per line): the last event wins
    parsable = []
    for line in stripped.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            json.loads(line)
        except ValueError:
            continue
        parsable.append(line)
    if len(parsable) >= 2:
        return json.loads(parsable[-1]), ""
    balanced = _first_balanced(stripped)
    if balanced is not None:
        try:
            return json.loads(balanced), ""
        except ValueError:
            pass
    return None, "no valid JSON found in the reply"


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


def _first_balanced(text: str) -> str | None:
    """The first complete JSON object/array, respecting strings and escapes."""
    start = -1
    opener = closer = ""
    for index, char in enumerate(text):
        if char in "{[":
            start, opener = index, char
            closer = "}" if char == "{" else "]"
            break
    if start < 0:
        return None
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
                return text[start : index + 1]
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


def parse_reply(
    text: str, schema_model: type[BaseModel] | None, *, element: str = ""
) -> tuple[BaseModel | dict[str, Any] | None, list[Finding]]:
    data, reason = extract_json(text)
    if data is None:
        return None, [error("E_SCHEMA", f"reply is not valid JSON: {reason}", element=element)]
    return validate_payload(data, schema_model, element=element)
