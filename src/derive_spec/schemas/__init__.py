"""Packaged JSON Schemas (Draft 2020-12) and validator helpers."""

from __future__ import annotations

import json
from functools import cache
from importlib import resources
from typing import Any

from jsonschema import Draft202012Validator

SPEC_STATEMENTS = "spec-statements"
ARCHITECTURE_MAP = "architecture-map"
DRAFT_SUBMISSION = "draft-submission"
PROPOSAL_PLAN = "proposal-plan"
REFEREE_VERDICT = "referee-verdict"
FOLD_SUBMISSION = "fold-submission"


@cache
def load(name: str) -> dict[str, Any]:
    """Return the parsed schema called ``<name>.schema.json``."""
    text = resources.files(__package__).joinpath(f"{name}.schema.json").read_text(encoding="utf-8")
    return json.loads(text)


@cache
def validator(name: str) -> Draft202012Validator:
    schema = load(name)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def errors(name: str, instance: Any) -> list[tuple[str, str]]:
    """Validate ``instance`` and return ``(json_path, message)`` pairs, sorted for stable output."""
    found = [(e.json_path, e.message) for e in validator(name).iter_errors(instance)]
    return sorted(found)
