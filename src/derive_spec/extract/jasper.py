"""JasperReports templates (``.jrxml``): report parameters and the SQL behind the report.

One symbol ``report:<name>`` per template, plus ``report:<name>/parameter:<p>`` children; the query text is
kept with its line span so statements can cite it as evidence.
"""

from __future__ import annotations

import re
from pathlib import Path

from derive_spec import textio
from derive_spec.extract.xmltree import parse_file
from derive_spec.index import EntryPoint, Index, Symbol

_READ = re.compile(r"\b(?:FROM|JOIN)\s+\"?([\w$#.]+)\"?", re.I)


def extract(path: Path, rel: str) -> Index | None:
    if path.suffix.lower() != ".jrxml":
        return None
    try:
        root = parse_file(path)
    except Exception:
        return None
    if root.tag != "jasperReport":
        return None
    name = root.get("name") or path.stem
    idx = Index(
        files={
            rel: {
                "lang": "jrxml",
                "sha256": textio.sha256_file(path),
                "lines": len(textio.read_lines(path)),
                "encoding": textio.encoding_of(path),
            }
        }
    )
    query = root.find("queryString")
    params = [{"name": p.get("name"), "type": p.get("class"), "line": p.line} for p in root.iter("parameter")]
    sym = Symbol(
        id=f"report:{name}",
        file=rel,
        lang="jrxml",
        kind="report",
        name=name,
        start=1,
        end=idx.files[rel]["lines"],
        names=[f"report:{name}", name],
        attrs={
            "parameters": params,
            "query": (query.text.strip() or None) if query is not None else None,
            "query_lines": [query.line, query.end] if query is not None else None,
            "tables_read": sorted(set(_READ.findall(query.text))) if query is not None and query.text else [],
        },
    )
    idx.symbols.append(sym)
    idx.entrypoints.append(
        EntryPoint(
            id=f"report:{name}",
            kind="report",
            symbol=sym.id,
            attrs={"parameters": [p["name"] for p in params]},
        )
    )
    idx._reindex()
    return idx
