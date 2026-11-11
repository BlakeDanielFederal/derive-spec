"""The markdown grammar a port spec shares between its writer (propose) and its
reader (reconcile): requirement headings, the evidence keys a requirement's name
ends with, and the `**Legacy**:` line (add-legacy-reference-in-specs D1–D4).

It imports models and textio only, so reconcile keeps its models-only rule.

The legacy line names where a key's behavior lives in the legacy code, one line per
key of the requirement's name, before the requirement's first `####` heading::

    **Legacy**: RULE-012 — `conduit/user/views.py:63-64` in `update_user`; also cited `…:57-66`

ds2 writes it from the rule card after each specs draft (`stamp`), never the model;
every copy of a spec embedded in a drafting prompt leaves it out (`strip`), so no
call key moves. openspec reads a `**Label**:` line as metadata, outside the
requirement text; reconcile reads it onto `Requirement.legacy`, outside the compared
text (`read_line`).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

from derive_spec_v2.models.rules import CITATION_RE, RuleCard
from derive_spec_v2.textio import Fences, one_line

__all__ = [
    "KEY_PATTERN",
    "KEY_RE",
    "LEGACY_LABEL",
    "REQUIREMENT_RE",
    "LegacyRef",
    "is_legacy_line",
    "legacy_line",
    "other_ranges",
    "read_line",
    "requirement_keys",
    "stamp",
    "strip",
]

# ---------------------------------------------------------------------------
# requirement headings and their keys

KEY_PATTERN = r"RULE-\d+|[a-z0-9][a-z0-9-]*/h\d+"
KEY_RE = re.compile(rf"^(?:{KEY_PATTERN})$")
REQUIREMENT_RE = re.compile(r"^###\s+Requirement:\s*(?P<name>.+?)\s*$")
_SUFFIX_RE = re.compile(r"\((?P<keys>[^()]*)\)\s*$")


def requirement_keys(name: str) -> tuple[str, ...]:
    """The evidence keys a requirement's name ends with: `(RULE-017)` or `(RULE-017, RULE-039)`."""
    match = _SUFFIX_RE.search(name)
    if match is None:
        return ()
    return tuple(part.strip() for part in match.group("keys").split(",") if KEY_RE.match(part.strip()))


# ---------------------------------------------------------------------------
# the legacy line

LEGACY_LABEL = "**Legacy**:"
# up to three spaces of indent (four would be a code block); the label in any case
_LEGACY_RE = re.compile(r"^ {0,3}\*\*legacy\*\*:", re.IGNORECASE)
_SPAN_RE = re.compile(r"`(?P<text>[^`\n]+)`")
_ANCHOR_RE = re.compile(r"`[^`\n]*`\s+in\s+`(?P<anchor>[^`\n]+)`")
_KEY_TOKEN_RE = re.compile(rf"(?<![\w/-])(?:{KEY_PATTERN})(?![\w/-])")
# openspec treats any level-4 heading as a scenario: the line goes before the first
_SCENARIO_LEVEL_RE = re.compile(r"^####\s")
# where a requirement block ends: a heading above scenario level, or a thematic break
_BLOCK_END_RE = re.compile(r"^(?:#{1,3}\s|\s*(?:-{3,}|\*{3,}|_{3,})\s*$)")


@dataclass(frozen=True)
class LegacyRef:
    """One `**Legacy**:` line as read: its key ("" when it names none), every
    backticked span that is one citation (as written), and the anchor."""

    key: str
    ranges: tuple[str, ...]
    anchor: str = ""
    line: str = ""  # the line, whitespace-collapsed


def is_legacy_line(line: str) -> bool:
    return _LEGACY_RE.match(line) is not None


def other_ranges(card: RuleCard) -> list[str]:
    """The card's other sightings as parity writes `Also cited:` — each through
    `one_line(…, 200)`, repeats of the citation and duplicates dropped."""
    seen = {card.source}
    ranges: list[str] = []
    for raw in card.alsoCited:
        cited = one_line(raw, 200).strip("`")
        if cited and cited not in seen:
            seen.add(cited)
            ranges.append(cited)
    return ranges


def legacy_line(key: str, card: RuleCard) -> str:
    """D1's line for one key, from its card: the citation as the card holds it, the
    anchor as parity writes `Anchor:` (`one_line(…, 160)`), the other ranges."""
    line = f"{LEGACY_LABEL} {key} — `{card.source}`"
    anchor = one_line(card.anchor, 160) if card.anchor else ""
    if anchor:
        line += f" in `{anchor}`"
    extras = other_ranges(card)
    if extras:
        line += "; also cited " + ", ".join(f"`{cited}`" for cited in extras)
    return line


def read_line(line: str) -> LegacyRef | None:
    """A `**Legacy**:` line, read tolerantly (hand edits happen): the first evidence
    key before the first backticked span, every span that parses as one citation,
    and the span after ` in `. None for any other line."""
    match = _LEGACY_RE.match(line)
    if match is None:
        return None
    rest = line[match.end() :]
    spans = list(_SPAN_RE.finditer(rest))
    head = rest[: spans[0].start()] if spans else rest
    key = _KEY_TOKEN_RE.search(head)
    anchor = _ANCHOR_RE.search(rest)
    anchor_at = anchor.start("anchor") if anchor else -1
    ranges = tuple(
        span.group("text").strip()
        for span in spans
        if span.start("text") != anchor_at and CITATION_RE.match(span.group("text").strip())
    )
    return LegacyRef(
        key=key.group(0) if key else "",
        ranges=ranges,
        anchor=anchor.group("anchor").strip() if anchor else "",
        line=" ".join(line.split()),
    )


def strip(text: str) -> str:
    """The spec without its `**Legacy**:` lines: each line outside a fence goes, with
    one adjacent blank line — the one after it, else the one before — so
    `strip(stamp(x)) == x` for a draft without such lines (D2)."""
    lines = text.split("\n")
    fences = Fences()
    drop = {i for i, line in enumerate(lines) if not fences.inside(line) and is_legacy_line(line)}
    if not drop:
        return text
    kept: list[str] = []
    i = 0
    while i < len(lines):
        if i not in drop:
            kept.append(lines[i])
            i += 1
            continue
        after = i + 1
        if after < len(lines) and after not in drop and not lines[after].strip():
            i += 2  # the line and the blank after it
            continue
        if kept and not kept[-1].strip():
            kept.pop()  # the blank before it
        i += 1
    return "\n".join(kept)


def stamp(text: str, cards: Mapping[str, RuleCard]) -> str:
    """The spec with ds2's `**Legacy**:` lines: the draft's own lines removed first,
    then one line per key a requirement's name ends with and ``cards`` holds, in the
    name's order, before the block's first `####` heading outside a fence (at the
    block's end when it has none). After a blank line each line is followed by one;
    where the description runs straight into the heading, each is preceded by one
    instead — either way `strip` restores the draft."""
    lines = strip(text).split("\n")
    inserts: list[tuple[int, list[str]]] = []

    def insert(at: int, keys: tuple[str, ...]) -> None:
        written = [legacy_line(key, cards[key]) for key in dict.fromkeys(keys) if key in cards]
        if not written:
            return
        after_blank = at > 0 and not lines[at - 1].strip()
        block: list[str] = []
        for line in written:
            block += [line, ""] if after_blank else ["", line]
        inserts.append((at, block))

    fences = Fences()
    pending: tuple[str, ...] | None = None  # keys of the open requirement still owed lines
    last = -1  # the open requirement's last non-blank line
    for i, line in enumerate(lines):
        if fences.inside(line):
            if pending is not None:
                last = i
            continue
        requirement = REQUIREMENT_RE.match(line)
        if pending is not None:
            if requirement or _BLOCK_END_RE.match(line):
                insert(last + 1, pending)
                pending = None
            elif _SCENARIO_LEVEL_RE.match(line):
                insert(i, pending)
                pending = None
                continue
        if requirement:
            pending, last = requirement_keys(requirement.group("name")), i
        elif pending is not None and line.strip():
            last = i
    if pending is not None:
        insert(last + 1, pending)
    for at, block in reversed(inserts):
        lines[at:at] = block
    return "\n".join(lines)
