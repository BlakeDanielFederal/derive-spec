"""Java ``.properties`` files: ``key=value`` pairs, with backslash line continuations.

These are the resolution targets of ``@Value("${key}")`` injections and ``context:property-placeholder`` files.
Symbols are ``prop:<key>`` with the value in attrs.
"""

from __future__ import annotations

import re
from pathlib import Path

from derive_spec import textio
from derive_spec.index import Index, Symbol

_SEP = re.compile(r"^((?:[^=: \t\\]|\\.)*[^ \t\\])(?:[ \t]*[=:][ \t]*|[ \t]+)(.*)$")


def extract(path: Path, rel: str) -> Index | None:
    if path.suffix != ".properties":
        return None
    lines = textio.read_lines(path)
    idx = Index(
        files={
            rel: {
                "lang": "properties",
                "sha256": textio.sha256_file(path),
                "lines": len(lines),
                "encoding": textio.encoding_of(path),
            }
        }
    )

    # Join lines continued with a trailing backslash.
    logical: list[tuple[int, str]] = []
    buf: list[str] = []
    start = 1
    for no, line in enumerate(lines, 1):
        if not buf:
            start = no
        line = line if not buf else line.lstrip()  # continuation lines skip leading whitespace
        if re.search(r"(?<!\\)\\$", line):
            buf.append(line[:-1])
            continue
        buf.append(line)
        logical.append((start, "".join(buf)))
        buf = []
    if buf:
        logical.append((start, "".join(buf)))

    for line_no, text in logical:
        stripped = text.strip()
        if not stripped or stripped.startswith(("#", "!")):
            continue
        m = _SEP.match(text)
        if m:
            key, value = m.group(1).replace("\\ ", " "), m.group(2).strip()
        else:
            key, value = stripped, ""
        if not key:
            continue
        idx.symbols.append(
            Symbol(
                id=f"prop:{key}",
                file=rel,
                lang="properties",
                kind="property",
                name=key,
                start=line_no,
                end=line_no,
                names=[f"prop:{key}", key],
                attrs={"value": value},
            )
        )
    idx._reindex()
    return idx
