"""Text I/O helpers: untrusted-value sanitizing, fencing, atomic writes.

`one_line` and `block` derive from Anthropic's code-modernization plugin
(Apache-2.0, see NOTICE): every value that came out of mined code is written as
plain text on one line where it is a heading or a table cell, and multi-line
values may never open a heading or a fence.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

__all__ = [
    "FENCE_RE",
    "Fences",
    "block",
    "canonical_json",
    "fence",
    "normalize_ws",
    "one_line",
    "read_text",
    "sha256_hex",
    "sha256_text",
    "write_bytes_atomic",
    "write_text_atomic",
]


def one_line(value: object, limit: int = 300) -> str:
    """Untrusted value as one line: whitespace folded, pipes and backticks
    neutralized (table/heading safe), truncated with an ellipsis."""
    text = " ".join(str(value if value is not None else "").split())
    text = text.replace("|", "/").replace("`", "'")
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def block(value: object) -> str:
    """Multi-line untrusted value: keep the lines, but never let a value open a
    heading or a fence."""
    lines: list[str] = []
    for raw in str(value if value is not None else "").splitlines():
        line = raw.rstrip()
        if line.lstrip().startswith(("#", "```", "~~~")):
            line = "\\" + line.lstrip()
        lines.append(line)
    return "\n".join(lines).strip()


# a fenced code block (``` or ~~~, CommonMark-style) holds no headings, breaks, or labels
FENCE_RE = re.compile(r"^\s*(?P<fence>`{3,}|~{3,})(?P<info>.*)$")


class Fences:
    """Tracks fenced code blocks line by line, so markdown readers skip what is inside one."""

    def __init__(self) -> None:
        self.open = ""  # the opening fence while inside a block

    def inside(self, line: str) -> bool:
        """True when ``line`` opens, lies inside, or closes a fenced block."""
        match = FENCE_RE.match(line)
        fence, info = (match.group("fence"), match.group("info")) if match else ("", "")
        if not self.open:
            if not fence or (fence[0] == "`" and "`" in info):
                return False  # not a fence (a backtick run inside a line is inline code)
            self.open = fence
            return True
        if fence[:1] == self.open[0] and len(fence) >= len(self.open) and not info.strip():
            self.open = ""
        return True


def normalize_ws(value: object) -> str:
    """Whitespace folded to single spaces (for dedupe keys and comparisons)."""
    return " ".join(str(value if value is not None else "").split()).casefold()


def fence(marker: str, content: str) -> str:
    """Wrap untrusted content so an embedded marker cannot open or close the fence.

    Port of the plugin's fence(): a line that is just a (doubled or quoted)
    marker is stripped, then every ``<<<MARKER`` and ``MARKER>>>`` left anywhere
    in the content is removed — until none remains, so a removal cannot
    reassemble one (D4). Content without markers is unchanged.
    """
    strip_re = re.compile(rf"^\s*<?<<<?{re.escape(marker)}>?>?\s*$", re.MULTILINE)
    body = strip_re.sub("", content)
    opening, closing = f"<<<{marker}", f"{marker}>>>"
    while opening in body or closing in body:
        body = body.replace(opening, "").replace(closing, "")
    return f"<<<{marker}\n{body.strip()}\n{marker}>>>"


def read_text(path: Path) -> str:
    """Read a file of unknown provenance: try strict decodings, never crash."""
    data = path.read_bytes()
    for encoding in ("utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def write_text_atomic(path: Path, text: str) -> None:
    """Write a file so readers never see a partial version."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def write_bytes_atomic(path: Path, data: bytes) -> None:
    """``write_text_atomic`` for bytes kept exactly as given (a copied file)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json(obj: object) -> str:
    """Deterministic JSON — the backbone of call hashing and snapshot manifests."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
