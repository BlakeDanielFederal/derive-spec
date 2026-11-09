"""Cited-line excerpts for the judges (trim-redundant-extraction-checks, D4).

The referee and the fidelity judge used to open every cited file themselves; each
tool round-trip re-enters the context. ds2 reads the cited range once, with a few
lines of context, and embeds it — numbered — inside the rule's fence, so the
judge answers from the prompt and opens the file only for more. Mined text is
untrusted data: the fence strips any marker it holds and the prompt's untrusted
block covers it. Stdlib imports only.
"""

from __future__ import annotations

from pathlib import Path

from derive_spec_v2.models.rules import citation_range

CONTEXT_LINES = 3
MAX_LINES = 120  # a citation spanning more than this is excerpted from its start


def cited_excerpt(root: Path, citation: str, context: int = CONTEXT_LINES) -> str:
    """``NNN | text`` lines for the citation's range ± ``context``, clamped to the file,
    or ONE line saying why the lines could not be read. Never raises."""
    parsed = citation_range(citation.strip().strip("`"))
    if parsed is None:
        return "(cited lines could not be read: not a path:start-end citation)"
    rel, start, end = parsed
    if Path(rel).is_absolute() or ".." in Path(rel).parts:
        return "(cited lines could not be read: the path leaves the source root)"
    path = root / rel
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return f"(cited lines could not be read: {type(exc).__name__} on {rel})"
    lines = text.splitlines()
    if not lines or start > len(lines):
        return f"(cited lines could not be read: {rel} has {len(lines)} line(s), range starts at {start})"
    end = min(end, start + MAX_LINES - 1, len(lines))
    first = max(1, start - context)
    last = min(len(lines), end + context)
    width = len(str(last))
    return "\n".join(f"{n:>{width}} | {lines[n - 1].rstrip()}" for n in range(first, last + 1))


__all__ = ["CONTEXT_LINES", "cited_excerpt"]
