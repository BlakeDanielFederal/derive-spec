"""Oracle PL/SQL: procedures, functions, triggers, packages, tables.

Symbols: ``procedure:<NAME>``, ``function:<NAME>``, ``trigger:<NAME>``, ``package:<NAME>``, ``table:<NAME>``
(uppercased; SQL names are case-insensitive, and ``Index.resolve`` lower-cases when matching). Units keep the
tables they read and write and the PL/SQL units they call, so read→write claims can be checked without
leaving the layer.
"""

from __future__ import annotations

import re
from pathlib import Path

from derive_spec import textio
from derive_spec.index import Edge, Index, Symbol

_UNIT = re.compile(
    r"^\s*CREATE(?:\s+OR\s+REPLACE)?\s+(PROCEDURE|FUNCTION|TRIGGER|PACKAGE\s+BODY|PACKAGE)\s+\"?([\w$#]+)\"?",
    re.I,
)
_TABLE = re.compile(r"^\s*CREATE\s+(?:GLOBAL\s+TEMPORARY\s+)?TABLE\s+\"?([\w$#]+)\"?", re.I)
_READ = re.compile(r"\b(?:FROM|JOIN)\s+\"?([\w$#]+)\"?", re.I)
_WRITE = re.compile(
    r"\b(?:INSERT\s+INTO|UPDATE\s+(?!OF)|MERGE\s+INTO|DELETE\s+FROM|TRUNCATE\s+TABLE)\s+\"?([\w$#]+)\"?",
    re.I,
)
_CALL = re.compile(r"^\s*([A-Za-z][\w$#]*(?:\.[\w$#]+)?)\s*(?:\(|@)", re.M)
_END_NAME = re.compile(r"^\s*END\s+\"?([\w$#]+)\"?\s*;", re.I)
_SLASH = re.compile(r"^\s*/\s*$")
_BUILTINS = {"dbms_output", "dbms_sql", "dbms_standard", "pkg_util", "utl_"}


def _tables_in(text: str) -> tuple[set[str], set[str]]:
    return set(_READ.findall(text)), set(_WRITE.findall(text))


def extract(path: Path, rel: str) -> Index | None:
    if path.suffix.lower() != ".sql":
        return None
    lines = textio.read_lines(path)
    idx = Index(
        files={
            rel: {
                "lang": "sql",
                "sha256": textio.sha256_file(path),
                "lines": len(lines),
                "encoding": textio.encoding_of(path),
            }
        }
    )
    units: list[Symbol] = []

    no = 0
    while no < len(lines):
        line = lines[no]
        m = _UNIT.match(line)
        if m:
            kind = (
                m.group(1).upper().replace(" ", "_").lower()
            )  # procedure|function|trigger|package|package_body
            name = m.group(2).upper()
            start = no + 1
            end = len(lines)
            for tail in range(no + 1, len(lines)):
                if _SLASH.match(lines[tail]) or (
                    (match := _END_NAME.match(lines[tail])) and match.group(1).upper() == name
                ):
                    end = tail + 1
                    break
            body = "\n".join(lines[start - 1 : end])
            reads, writes = _tables_in(body)
            prefix = "package_body" if kind == "package_body" else kind
            if kind in ("package", "package_body"):
                prefix = "package"
            sym = Symbol(
                id=f"sql:{prefix}:{name}",
                file=rel,
                lang="sql",
                kind=prefix,
                name=name,
                start=start,
                end=end,
                names=[f"{prefix}:{name}", name],
                attrs={
                    "reads": sorted(reads),
                    "writes": sorted(writes),
                    "or_replace": "OR REPLACE" in line.upper(),
                },
            )
            idx.symbols.append(sym)
            units.append(sym)
            if prefix in ("procedure", "function", "trigger"):
                from derive_spec.index import EntryPoint

                idx.entrypoints.append(
                    EntryPoint(id=f"db_unit:{name}", kind="db_unit", symbol=sym.id, attrs={"unit": prefix})
                )
            no = end
            continue
        m = _TABLE.match(line)
        if m:
            name = m.group(1).upper()
            start = no + 1
            end = start
            for tail in range(no + 1, len(lines)):
                if (
                    lines[tail].strip().startswith(");")
                    or lines[tail].strip() == ");"
                    or (lines[tail].strip().startswith("(") is False and lines[tail].strip().endswith(";"))
                ):
                    end = tail + 1
                    break
            else:
                end = len(lines)
            cols = []
            for tail in range(no + 1, min(end - 1, no + 60)):
                cm = re.match(r"\s+\"?([\w$#]+)\"?\s+([A-Z][\w]*)", lines[tail])
                if cm and cm.group(1).upper() not in ("PRIMARY", "CONSTRAINT", "UNIQUE", "FOREIGN", "CHECK"):
                    cols.append({"name": cm.group(1).upper(), "type": cm.group(2)})
            idx.symbols.append(
                Symbol(
                    id=f"sql:table:{name}",
                    file=rel,
                    lang="sql",
                    kind="table",
                    name=name,
                    start=start,
                    end=end,
                    names=[f"table:{name}", name],
                    attrs={"columns": cols},
                )
            )
            no = end
            continue
        no += 1

    # call edges between units in this file (and to procedures the app is known to define elsewhere)
    known = {s.name for s in idx.symbols}
    for unit in units:
        body = "\n".join(lines[unit.start - 1 : unit.end])
        for target in set(_CALL.findall(body)):
            short = target.split(".")[-1].upper()
            if short == unit.name or target.lower().split(".")[0] in _BUILTINS:
                continue
            confidence = 1.0 if short in known else 0.6
            idx.edges.append(
                Edge(
                    src=unit.id,
                    dst=f"sql:procedure:{short}",
                    kind="calls",
                    confidence=confidence,
                    reason="",
                    file=rel,
                    line=unit.start,
                )
            )
    idx._reindex()
    return idx
