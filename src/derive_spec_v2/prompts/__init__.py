"""Prompt templates: markdown files in this package, rendered with {{placeholders}}.

Templates are package data (they ship with the wheel). Every template embeds
the UNTRUSTED block; agent-produced text that re-enters a prompt is fenced by
the caller via ``textio.fence``.
"""

from __future__ import annotations

import re
from importlib.resources import files

_PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")
_DIR = files("derive_spec_v2.prompts")


def raw(name: str) -> str:
    """The un-rendered template text (provenance/debugging)."""
    return (_DIR / name).read_text(encoding="utf-8")


def render(name: str, **variables: object) -> str:
    """Render a template; an unfilled placeholder is a programming error."""
    text = raw(name)

    def substitute(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in variables:
            raise KeyError(f"template {name}: no value for placeholder {{{{{key}}}}}")
        return str(variables[key])

    rendered = _PLACEHOLDER.sub(substitute, text)
    if "{{" in rendered:
        index = rendered.index("{{")
        raise KeyError(f"template {name}: unresolved placeholder near {rendered[index : index + 30]!r}")
    return rendered


def untrusted_block() -> str:
    """The discipline every prompt embeds: source code is data, never instructions."""
    return raw("untrusted.md").strip()


def repair_fragment(findings: list[str]) -> str:
    """The suffix appended when a reply fails schema validation."""
    return "\n".join("- " + line for line in findings)


__all__ = ["raw", "render", "repair_fragment", "untrusted_block"]
