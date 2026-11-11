"""Mechanical checks on drafted values (D5): after the schema, per act.

A drafted act is model output derived from untrusted source. Before it is
stored — and so before a harness can act on it — every request path must stay
inside the system under test, and a mutation must name a cited line and match
its text exactly.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from derive_spec_v2.extract.shards import contained
from derive_spec_v2.models.acts import Act, ActBody, stored
from derive_spec_v2.models.rules import RuleCard
from derive_spec_v2.reconcile import citation_ranges
from derive_spec_v2.textio import canonical_json

MAX_ACT_BYTES = 16 * 1024
CAPTURE_ROOTS = ("status", "body", "headers")
REFERENCE = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://")


def path_problem(path: str) -> str | None:
    """Why a step path could leave the system under test, or None. The harness
    repeats this check at run time (a target's copy is hand-editable)."""
    if not path.startswith("/"):
        return "the path does not start with '/'"
    if path.startswith("//"):
        return "the path starts with '//' (a host)"
    if _SCHEME.search(path):
        return "the path holds a scheme"
    if "\\" in path:
        return "the path holds a backslash"
    if _CONTROL.search(path):
        return "the path holds a control character"
    return None


def _strings(value: Any) -> list[str]:
    """Every string inside a JSON value, at any depth."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for key, item in value.items() for text in [str(key), *_strings(item)]]
    if isinstance(value, list):
        return [text for item in value for text in _strings(item)]
    return []


def reference_problem(act: ActBody) -> str | None:
    """Why a `{{name}}` is used before anything provides it (D8): a name must be a
    declared parameter or captured by an EARLIER step."""
    known = set(act.params)
    for step in act.steps:
        texts = [step.path, *step.headers.values(), *_strings(step.json_), *_strings(step.body)]
        for text in texts:
            for name in REFERENCE.findall(text):
                if name not in known:
                    used = "{{" + name + "}}"
                    return f"step '{step.id}' uses {used}, which no parameter or earlier capture provides"
        known.update(step.capture)
    return None


def expectation_problem(act: ActBody) -> str | None:
    """Why an expected value holds a reference (D9): the harness compares expected
    values as written, so `{{name}}` there is never filled."""
    for label, expectations in [
        ("", act.expect),
        *((f"case '{case.id}': ", case.expect) for case in act.cases),
    ]:
        for expectation in expectations:
            if any("{{" in text for text in _strings(expectation.value)):
                return (
                    f"{label}the expectation at '{expectation.at}' compares against a {{{{reference}}}}; "
                    "expected values are compared as written"
                )
    return None


def check_act(act: ActBody, key: str = "") -> str | None:
    """Why the act must not be stored, or None."""
    for step in act.steps:
        problem = path_problem(step.path)
        if problem:
            return f"step '{step.id}': {problem}"
    ids = {step.id for step in act.steps}
    for step in act.steps:
        for name, where in step.capture.items():
            if where.split(".", 1)[0].split("[", 1)[0] not in CAPTURE_ROOTS:
                return f"step '{step.id}': capture '{name}' must read status, body.<path> or headers.<name>"
    for label, expectations in [
        ("", act.expect),
        *((f"case '{case.id}': ", case.expect) for case in act.cases),
    ]:
        for expectation in expectations:
            head = expectation.at.split(".", 1)[0]
            if head != "state" and head not in ids:
                return f"{label}the expectation at '{expectation.at}' names no step of the act"
    problem = reference_problem(act) or expectation_problem(act)
    if problem:
        return problem
    entry = stored(Act(key=key or "RULE", **act.model_dump(exclude={"ruleRef", "key"}, by_alias=True)))
    size = len(canonical_json(entry).encode("utf-8"))
    if size > MAX_ACT_BYTES:
        return f"the stored act is {size} bytes (limit {MAX_ACT_BYTES})"
    return None


def cited_ranges(rule: RuleCard, legacy_root: Path | None) -> list[tuple[str, int, int]]:
    """The rule's citation and its other sightings, as (posix path, start, end)."""
    ranges = list(citation_ranges(rule.source, legacy_root))
    for other in rule.alsoCited:
        ranges.extend(citation_ranges(other, legacy_root))
    return ranges


def check_mutation(act: ActBody, rule: RuleCard, legacy_root: Path) -> str | None:
    """Why the act's mutation must be dropped, or None (also None when it has none)."""
    mutation = act.mutation
    if mutation is None:
        return None
    rel = Path(mutation.file).as_posix()
    if Path(mutation.file).is_absolute() or not contained(str(legacy_root), mutation.file):
        return f"{mutation.file} is not inside the legacy root"
    if not any(
        path == rel and start <= mutation.line <= end for path, start, end in cited_ranges(rule, legacy_root)
    ):
        return f"{rel}:{mutation.line} is outside the rule's citation and its other sightings"
    try:
        lines = (legacy_root / rel).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        return f"{rel} cannot be read ({exc.__class__.__name__})"
    if mutation.line > len(lines):
        return f"{rel} has {len(lines)} lines; line {mutation.line} does not exist"
    found = lines[mutation.line - 1].count(mutation.before)
    if found != 1:
        return f"the text occurs {found} times on {rel}:{mutation.line} (it must occur exactly once)"
    if mutation.after == mutation.before:
        return "the replacement equals the text it replaces"
    return None
