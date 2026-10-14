"""Normalize the raw Joern export of a JS/TS CPG (jssrc2cpg) into index symbols, units and edges.

Covers the legacy jQuery files under ``src/main/webapp/js`` and the Angular dashboard. Joern names JS methods
by their nesting path: ``<file>::program:OrderService:summary``.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from derive_spec import textio
from derive_spec.index import Edge, Index, Symbol
from derive_spec.index.edges import add_call_edges

# HttpClient.get('/x.do'), $.ajax({url: 'x.do'}), $.post('x.do'), fetch('x.do')
_URL_CALLS = {"get", "post", "put", "delete", "patch", "ajax", "getJSON", "load", "fetch"}
_URL_LITERAL = re.compile(r"""["']([^"']+\.(?:do|json|htm|html)(?:\?[^"']*)?|/[\w./{}-]+)["']""")


def normalize(raw: dict[str, Any], source_root: Path, cpg_id: str | None = None) -> Index:
    idx = Index(cpg_id=cpg_id, meta={"js": {"language": raw.get("meta", {}).get("language")}})
    class_names = {t["name"] for t in raw.get("types", []) if t.get("line")}
    methods: list[Symbol] = []
    for m in raw.get("methods", []):
        rel, line = m.get("filename"), m.get("line")
        if not rel or rel == "<empty>" or not line:
            continue
        path = source_root / rel
        if rel not in idx.files and path.exists():
            lang = "ts" if rel.endswith(".ts") else "js"
            idx.files[rel] = {
                "lang": lang,
                "sha256": textio.sha256_file(path),
                "lines": len(textio.read_lines(path)),
                "encoding": textio.encoding_of(path),
            }
        segments = (
            m["fullName"].split("::program", 1)[-1].strip(":").split(":")
            if "::program" in m["fullName"]
            else []
        )
        segments = [s for s in segments if s]
        name = m["name"]
        parent_seg = segments[-2] if len(segments) >= 2 else None
        if name == ":program":
            kind, names = "module", [Path(rel).name]
        elif name.startswith("<lambda>") or name == "anonymous":
            kind, names = "lambda", []
        elif name == "<init>":
            kind, names = "constructor", [f"{parent_seg}#<init>"] if parent_seg else []
        else:
            kind = "method" if parent_seg in class_names else "function"
            names = [name]
            if parent_seg:
                names += [f"{parent_seg}#{name}", f"{parent_seg}.{name}"]
        sym = Symbol(
            id=f"js:method:{m['fullName']}",
            file=rel,
            lang="ts" if rel.endswith(".ts") else "js",
            kind=kind,
            name=name,
            start=line,
            end=m.get("lineEnd") or line,
            names=names,
            attrs={"full_name": m["fullName"], "path": segments},
        )
        methods.append(sym)
        idx.symbols.append(sym)
        idx.units[sym.id] = {
            "controls": [
                {"line": c["line"], "type": c["type"], "code": c["code"]} for c in m.get("controls", [])
            ],
            "returns": [{"line": r["line"], "code": r["code"]} for r in m.get("returns", [])],
            "literals": [{"line": lit["line"], "code": lit["code"]} for lit in m.get("literals", [])],
            "calls": [
                {
                    "line": c["line"],
                    "name": c["name"],
                    "target": c["methodFullName"],
                    "dispatch": c["dispatch"],
                    "callees": c.get("callees", []),
                    "code": c["code"],
                }
                for c in m.get("calls", [])
            ],
            "flows": [],
        }

    by_full = {s.attrs["full_name"]: s for s in methods}
    for s in methods:  # parent = enclosing method from the nesting path
        path = s.attrs["path"]
        if len(path) >= 2:
            parent_full = s.attrs["full_name"].rsplit(":", 1)[0]
            if parent_full in by_full:
                s.parent = by_full[parent_full].id

    add_call_edges(idx, methods, "js:method:")
    _http_client_edges(idx, methods)
    idx._reindex()
    return idx


def _http_client_edges(idx: Index, methods: list[Symbol]) -> None:
    """Record URLs that client code calls; the linker resolves them to http entry points."""
    for m in methods:
        for call in idx.units[m.id]["calls"]:
            if call["name"] not in _URL_CALLS:
                continue
            for url in _URL_LITERAL.findall(call["code"]):
                idx.edges.append(
                    Edge(
                        src=m.id,
                        dst=f"url:{url.split('?')[0]}",
                        kind="ajax_calls",
                        confidence=0.9,
                        reason=f"{call['name']}({url})",
                        file=m.file,
                        line=call["line"],
                    )
                )
