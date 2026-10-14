"""Source text access shared by extractors, the verifier and context bundles.

Legacy repos mix encodings (ncr-dev has cp1252 files), so reads try UTF-8 first and fall back to cp1252.
Line numbering is identical either way because both decoders keep newlines intact.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path

ENCODINGS = ("utf-8", "cp1252", "latin-1")


@lru_cache(maxsize=4096)
def _read(path: str, mtime_ns: int) -> tuple[str, str]:
    data = Path(path).read_bytes()
    for enc in ENCODINGS:
        try:
            return data.decode(enc), enc
        except UnicodeDecodeError:
            continue
    raise AssertionError("latin-1 decodes any byte string")


def read_text(path: Path) -> str:
    return _read(str(path), path.stat().st_mtime_ns)[0]


def read_lines(path: Path) -> list[str]:
    """File lines without line terminators; index 0 is line 1."""
    return read_text(path).splitlines()


def encoding_of(path: Path) -> str:
    return _read(str(path), path.stat().st_mtime_ns)[1]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def line_range_text(lines: list[str], start: int, end: int) -> str:
    """Text of 1-based inclusive ``start..end``; empty when out of range."""
    if start < 1 or end < start or start > len(lines):
        return ""
    return "\n".join(lines[start - 1 : min(end, len(lines))])


def normalize_ws(text: str) -> str:
    """Collapse all whitespace runs to one space, for anchor matching across line breaks and indentation."""
    return " ".join(text.split())
