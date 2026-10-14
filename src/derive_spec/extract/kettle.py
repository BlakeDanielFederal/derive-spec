"""Pentaho Kettle: data-integration transformations (``.ktr``) and jobs (``.kjb``), both XML.

Transformations get a ``ktr:<file>`` symbol plus one ``ktr:<file>/<step>`` per step; SQL-bearing steps keep
their query, table names, connection and the hops between steps as ``calls`` edges. Jobs (.kjb) are ``etl_job``
entry points with one symbol per entry.
"""

from __future__ import annotations

import re
from pathlib import Path

from derive_spec import textio
from derive_spec.extract.xmltree import parse_file
from derive_spec.index import Edge, EntryPoint, Index, Symbol

_FROM = re.compile(r"\b(?:FROM|JOIN)\s+\"?([\w$#.]+)\"?", re.I)
_INTO = re.compile(r"\b(?:INSERT\s+INTO|UPDATE|MERGE\s+INTO|DELETE\s+FROM)\s+\"?([\w$#.]+)\"?", re.I)


def _sql_tables(sql: str) -> tuple[list[str], list[str]]:
    return sorted(set(_FROM.findall(sql))), sorted(set(_INTO.findall(sql)))


def extract(path: Path, rel: str) -> Index | None:
    if path.suffix.lower() not in (".ktr", ".kjb"):
        return None
    try:
        root = parse_file(path)
    except Exception:
        return None
    if root.tag not in {"transformation", "job"}:
        return None

    idx = Index(
        files={
            rel: {
                "lang": "ktr" if path.suffix == ".ktr" else "kjb",
                "sha256": textio.sha256_file(path),
                "lines": len(textio.read_lines(path)),
                "encoding": textio.encoding_of(path),
            }
        }
    )
    name = path.stem
    info_name = root.findtext("name", "").strip()
    if info_name:
        name = info_name
    lines_total = idx.files[rel]["lines"]
    idx.symbols.append(
        Symbol(
            id=f"{'ktr' if root.tag == 'transformation' else 'kjb'}:{name}",
            file=rel,
            lang=idx.files[rel]["lang"],
            kind="transformation" if root.tag == "transformation" else "job",
            name=name,
            start=1,
            end=lines_total,
            names=[f"{idx.files[rel]['lang']}:{name}", name],
        )
    )

    if root.tag == "transformation":
        steps: dict[str, Symbol] = {}
        for step in root.iter("step"):
            sname = step.findtext("name", "").strip()
            stype = step.findtext("type", "").strip()
            sql = step.findtext("sql", "").strip()
            table = step.findtext("table", "").strip()
            reads, writes = _sql_tables(sql) if sql else ([], [])
            if table and any(k in stype.lower() for k in ("output", "insert", "update", "delete")):
                if table not in writes:
                    writes.append(table)
            elif table and stype in {"TableInput", "DbLookup", "DatabaseLookup"} and table not in reads:
                reads.append(table)
            sym = Symbol(
                id=f"ktr:{name}/{sname}",
                file=rel,
                lang="ktr",
                kind="step",
                name=sname,
                start=step.line,
                end=step.end,
                names=[f"ktr:{name}/{sname}", sname],
                parent=f"ktr:{name}",
                attrs={
                    "type": stype,
                    "connection": step.findtext("connection", "").strip() or None,
                    "sql": sql or None,
                    "table": table or None,
                    "reads": reads,
                    "writes": writes,
                },
            )
            steps[sname] = sym
            idx.symbols.append(sym)
        for hop in root.iter("hop"):
            src, dst = hop.findtext("from", "").strip(), hop.findtext("to", "").strip()
            if src in steps and dst in steps:
                idx.edges.append(
                    Edge(
                        src=steps[src].id,
                        dst=steps[dst].id,
                        kind="calls",
                        confidence=1.0,
                        reason="hop",
                        file=rel,
                        line=hop.line,
                    )
                )
    else:  # .kjb job
        idx.entrypoints.append(
            EntryPoint(
                id=f"etl_job:{name}",
                kind="etl_job",
                symbol=f"kjb:{name}",
                attrs={"description": root.findtext("description", "").strip() or None},
            )
        )
        for entry in root.find("entries").iter("entry") if root.find("entries") is not None else []:
            ename = entry.findtext("name", "").strip()
            etype = entry.findtext("type", "").strip()
            idx.symbols.append(
                Symbol(
                    id=f"kjb:{name}/{ename}",
                    file=rel,
                    lang="kjb",
                    kind="entry",
                    name=ename,
                    start=entry.line,
                    end=entry.end,
                    names=[f"kjb:{name}/{ename}", ename],
                    parent=f"kjb:{name}",
                    attrs={"type": etype, "filename": entry.findtext("filename", "").strip() or None},
                )
            )
    idx._reindex()
    return idx
