"""Text-level edits to YAML config files, so the operator's comments and layout survive.

Shared by handoff (the target's ``operations`` guidance) and parity (the
``parity`` keys). Each caller re-parses its result and falls back to a full
re-dump when the text edit does not produce the expected mapping.
"""

from __future__ import annotations

import re

import yaml

TOP_LEVEL_KEY = re.compile(r"^([A-Za-z_][\w-]*)\s*:")


def indent_of(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def is_content(line: str) -> bool:
    stripped = line.strip()
    return bool(stripped) and not stripped.startswith("#")


def block_end(lines: list[str], start: int, indent: int) -> int:
    """One past the last content line of the block whose key sits at ``lines[start]``
    (indent ``indent``); an indentless list (``- item`` at the key's indent) belongs to it."""
    last = start
    for j in range(start + 1, len(lines)):
        if not is_content(lines[j]):
            continue
        ind = indent_of(lines[j])
        if ind < indent or (ind == indent and not lines[j].lstrip().startswith("- ")):
            break
        last = j
    return last + 1


def child_line(lines: list[str], start: int, end: int, key: str) -> int | None:
    """The line of ``key:`` among the direct children of the block lines[start+1:end]."""
    indent = None
    for i in range(start + 1, end):
        if not is_content(lines[i]):
            continue
        indent = indent_of(lines[i]) if indent is None else indent
        if indent_of(lines[i]) == indent and re.match(rf"^\s*{re.escape(key)}\s*:", lines[i]):
            return i
    return None


def child_indent(lines: list[str], start: int, end: int, default: int) -> int:
    return next((indent_of(lines[i]) for i in range(start + 1, end) if is_content(lines[i])), default)


def empty_value(line: str) -> bool:
    value = line.split(":", 1)[1].strip()
    return not value or value.startswith("#")


def insert_scalar_keys(text: str, key: str, missing: dict[str, str]) -> str | None:
    """Add ``missing`` scalar keys under the top-level block ``key`` at the indent its
    children use, or append the whole block when there is none. None when the block's
    value is inline or flow-style (not one this edits)."""
    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"

    def rendered(indent: int) -> list[str]:
        return [
            " " * indent + yaml.safe_dump({k: v}, allow_unicode=True, width=1000) for k, v in missing.items()
        ]

    top = next(
        (i for i, ln in enumerate(lines) if (m := TOP_LEVEL_KEY.match(ln)) and m.group(1) == key), None
    )
    if top is None:
        prefix = "".join(lines)
        return prefix + ("\n" if prefix.strip() else "") + f"{key}:\n" + "".join(rendered(2))
    if not empty_value(lines[top]):
        return None
    end = block_end(lines, top, 0)
    lines[end:end] = rendered(child_indent(lines, top, end, 2))
    return "".join(lines)
