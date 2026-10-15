"""Normalize the raw Joern export of a Java CPG (javasrc2cpg) into index symbols, units, edges and entry points."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any

from derive_spec import textio
from derive_spec.index import EntryPoint, Index, Symbol
from derive_spec.index import java_annotations as ann
from derive_spec.index.edges import add_call_edges
from derive_spec.index.source import block_end, statement_end

STEREOTYPES = {
    "Controller",
    "RestController",
    "Service",
    "Component",
    "Repository",
    "Configuration",
    "Entity",
}
MAPPINGS = {"RequestMapping", "GetMapping", "PostMapping", "PutMapping", "DeleteMapping", "PatchMapping"}
INJECTIONS = {"Autowired", "Inject", "Resource", "PersistenceContext", "Value"}
MESSAGE_ANNOTATIONS = {"MessageMapping", "SubscribeMapping", "KafkaListener", "JmsListener", "RabbitListener"}
BATCH_ROLES = {
    "org.springframework.batch.item.ItemProcessor": "processor",
    "org.springframework.batch.item.ItemReader": "reader",
    "org.springframework.batch.item.ItemWriter": "writer",
    "org.springframework.batch.core.step.tasklet.Tasklet": "tasklet",
}
WORKFLOW_TYPES = ("JavaDelegate", "TaskListener", "ExecutionListener")
MAX_FLOWS_PER_METHOD = 20


def _parsed_annotations(raw: list[dict]) -> list[dict[str, Any]]:
    out = []
    for a in raw:
        name, args = ann.parse(a.get("code", ""))
        out.append(
            {"name": name or a.get("name"), "args": args, "code": a.get("code"), "line": a.get("line")}
        )
    return out


def _span_start(line: int, annotations: list[dict]) -> int:
    lines = [a["line"] for a in annotations if a.get("line")]
    return min([line, *lines])


def _simple(type_full: str) -> str:
    return re.split(r"[.$]", type_full)[-1]


def _kind_of_type(lines: list[str], line: int, name: str) -> str:
    window = " ".join(lines[max(0, line - 1) : line + 2])
    m = re.search(rf"\b(class|interface|enum|@interface|record)\s+{re.escape(name)}\b", window)
    return {"@interface": "annotation"}.get(m.group(1), m.group(1)) if m else "class"


def _flows(raw: list[dict]) -> list[list[dict]]:
    seen, out = set(), []
    for f in raw:
        path = [
            {"line": n.get("line"), "code": n.get("code"), "method": n.get("method"), "node": n.get("id")}
            for n in f.get("path", [])
        ]
        if not path:
            continue
        key = (path[0]["line"], path[-1]["line"], path[-1]["code"])
        if key in seen:
            continue
        seen.add(key)
        out.append(path)
        if len(out) >= MAX_FLOWS_PER_METHOD:
            break
    return out


def normalize(raw: dict[str, Any], source_root: Path, cpg_id: str | None = None) -> Index:
    idx = Index(cpg_id=cpg_id, meta={"java": {"language": raw.get("meta", {}).get("language")}})
    lines_cache: dict[str, list[str]] = {}

    def lines_of(rel: str) -> list[str]:
        if rel not in lines_cache:
            path = source_root / rel
            lines_cache[rel] = textio.read_lines(path) if path.exists() else []
            if path.exists():
                idx.files[rel] = {
                    "lang": "java",
                    "sha256": textio.sha256_file(path),
                    "lines": len(lines_cache[rel]),
                    "encoding": textio.encoding_of(path),
                }
        return lines_cache[rel]

    types: dict[str, Symbol] = {}
    for t in raw.get("types", []):
        rel, line = t.get("filename"), t.get("line")
        if not rel or rel == "<empty>" or not line:
            continue
        src = lines_of(rel)
        anns = _parsed_annotations(t.get("annotations", []))
        start = _span_start(line, anns)
        end = block_end(src, line) or line
        names = {a["name"] for a in anns}
        attrs: dict[str, Any] = {
            "full_name": t["fullName"],
            "inherits": [i for i in t.get("inherits", []) if i != "java.lang.Object"],
            "annotations": anns,
            "stereotypes": sorted(names & STEREOTYPES),
            "modifiers": sorted(t.get("modifiers", [])),
        }
        for a in anns:
            if a["name"] == "RequestMapping":
                attrs["request_prefix"] = ann.mapping_paths(a["args"])
            if a["name"] == "Table":
                attrs["table"] = (a["args"].get("name") or [None])[0]
            if a["name"] == "NamedStoredProcedureQuery":
                attrs.setdefault("named_procedures", []).append(
                    {
                        "name": (a["args"].get("name") or [None])[0],
                        "procedure": (a["args"].get("procedureName") or [None])[0],
                    }
                )
            if a["name"] in {"Component", "Service", "Repository", "Controller", "RestController"} and a[
                "args"
            ].get("value"):
                attrs["bean_name"] = a["args"]["value"][0]
        for iface, role in BATCH_ROLES.items():
            if any(i.startswith(iface) for i in attrs["inherits"]):
                attrs["batch_role"] = role
        simple = _simple(t["fullName"])
        sym = Symbol(
            id=f"java:type:{t['fullName']}",
            file=rel,
            lang="java",
            kind=_kind_of_type(src, line, t["name"]),
            name=simple,
            start=start,
            end=end,
            names=[simple, t["fullName"]],
            attrs=attrs,
        )
        types[t["fullName"]] = sym
        idx.symbols.append(sym)

        for mem in t.get("members", []):
            mline = mem.get("line")
            if not mline:
                continue
            manns = _parsed_annotations(mem.get("annotations", []))
            mods = set(mem.get("modifiers", []))
            fattrs: dict[str, Any] = {
                "type": mem.get("type"),
                "annotations": manns,
                "modifiers": sorted(mods),
            }
            injected = [a["name"] for a in manns if a["name"] in INJECTIONS]
            if injected:
                fattrs["injected"] = injected[0]
            for a in manns:
                if a["name"] == "Value":
                    key = ann.property_key(" ".join(a["args"].get("value", [])))
                    if key:
                        fattrs["property"] = key
            fend = statement_end(src, mline) or mline
            if {"STATIC", "FINAL"} <= mods:
                decl = textio.line_range_text(src, mline, fend)
                m = re.search(r"=\s*(.+?);\s*$", decl, re.S)
                if m:
                    fattrs["value"] = m.group(1).strip()
            idx.symbols.append(
                Symbol(
                    id=f"java:field:{t['fullName']}.{mem['name']}",
                    file=rel,
                    lang="java",
                    kind="constant" if {"STATIC", "FINAL"} <= mods else "field",
                    name=mem["name"],
                    start=_span_start(mline, manns),
                    end=fend,
                    names=[f"{simple}.{mem['name']}", f"{t['fullName']}.{mem['name']}"],
                    parent=sym.id,
                    attrs=fattrs,
                )
            )

    method_syms: list[Symbol] = []
    for m in raw.get("methods", []):
        rel, line = m.get("filename"), m.get("line")
        if not rel or rel == "<empty>" or not line or m["name"].startswith("<operator>"):
            continue
        src = lines_of(rel)
        anns = _parsed_annotations(m.get("annotations", []))
        type_full = m.get("typeDecl") or ""
        simple = _simple(type_full) if type_full else ""
        name = m["name"]
        if name.startswith("<lambda>"):
            kind, names = "lambda", []
        elif name == "<init>":
            kind, names = "constructor", [f"{simple}#<init>", f"{type_full}#<init>"]
        elif name == "<clinit>":
            kind, names = "static_init", [f"{simple}#<clinit>"]
        else:
            kind, names = "method", [name, f"{simple}#{name}", f"{type_full}#{name}"]
        implicit = (
            kind == "constructor"
            and not m.get("lineEnd")
            and type_full in types
            and types[type_full].start <= line <= types[type_full].start + 3
        )
        end = line if implicit else (m.get("lineEnd") or block_end(src, line) or line)
        params = [
            {
                "name": p["name"],
                "type": p["type"],
                "annotations": _parsed_annotations(p.get("annotations", [])),
            }
            for p in m.get("params", [])
            if p["name"] != "this"
        ]
        sym = Symbol(
            id=f"java:method:{m['fullName']}",
            file=rel,
            lang="java",
            kind=kind,
            name=name,
            start=_span_start(line, anns),
            end=end,
            names=names,
            parent=types[type_full].id if type_full in types else None,
            attrs={
                "full_name": m["fullName"],
                "signature": m.get("signature"),
                "modifiers": m.get("modifiers", []),
                "annotations": anns,
                "params": params,
                **({"implicit": True} if implicit else {}),
            },
        )
        method_syms.append(sym)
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
                    "receiver": c.get("receiverType"),
                    "callees": c.get("callees", []),
                    "code": c["code"],
                }
                for c in m.get("calls", [])
            ],
            "flows": _flows(m.get("flows", [])),
        }

    # Lambdas belong to the innermost named method around them.
    for lam in (s for s in method_syms if s.kind == "lambda"):
        host = min(
            (
                s
                for s in method_syms
                if s.kind != "lambda" and s.file == lam.file and s.contains(lam.start, lam.end)
            ),
            key=lambda s: s.end - s.start,
            default=None,
        )
        if host:
            lam.parent = host.id

    idx._reindex()
    add_call_edges(idx, method_syms, "java:method:")
    _injection_edges(idx, types)
    _entrypoints(idx, types, method_syms)
    idx._reindex()
    return idx


def _injection_edges(idx: Index, types: dict[str, Symbol]) -> None:
    from derive_spec.index import Edge

    for s in idx.symbols:
        if s.kind != "field" or "injected" not in s.attrs or s.attrs["injected"] == "Value":
            continue
        target = s.attrs.get("type") or ""
        idx.edges.append(
            Edge(
                src=s.parent or s.id,
                dst=f"java:type:{target}",
                kind="injects",
                confidence=1.0 if target in types else 0.5,
                reason=f"@{s.attrs['injected']} field {s.name}",
                file=s.file,
                line=s.start,
            )
        )


def _entrypoints(idx: Index, types: dict[str, Symbol], methods: list[Symbol]) -> None:
    ids: Counter[str] = Counter()

    def add(kind: str, sym: Symbol, attrs: dict[str, Any]) -> None:
        cls = sym.names[1].split("#")[0] if len(sym.names) > 1 else sym.name
        base = f"{kind}:{cls}#{sym.name}"
        ids[base] += 1
        eid = base if ids[base] == 1 else f"{base}~{ids[base]}"
        idx.entrypoints.append(EntryPoint(id=eid, kind=kind, symbol=sym.id, attrs=attrs))

    by_id = {t.id: t for t in types.values()}
    for m in methods:
        if m.kind != "method":
            continue
        owner = by_id.get(m.parent or "")
        anns = {a["name"]: a for a in m.attrs["annotations"]}
        security = [
            a["code"]
            for a in m.attrs["annotations"]
            if a["name"] in {"PreAuthorize", "Secured", "RolesAllowed"}
        ]
        role_list = sorted(
            {r for code in security for r in ann.roles(code)} | _secured_roles(m.attrs["annotations"])
        )
        mapping = next((a for a in m.attrs["annotations"] if a["name"] in MAPPINGS), None)
        if mapping:
            prefixes = (owner.attrs.get("request_prefix") if owner else None) or [""]
            paths = ann.mapping_paths(mapping["args"]) or [""]
            unit = idx.units.get(m.id, {})
            returned = [_returned_literal(r["code"]) for r in unit.get("returns", [])]
            views = sorted({v for v in returned if v and not v.startswith(("redirect:", "forward:"))})
            redirects = sorted({v for v in returned if v and v.startswith(("redirect:", "forward:"))})
            body = "ResponseBody" in anns or (
                owner and "RestController" in owner.attrs.get("stereotypes", [])
            )
            add(
                "http",
                m,
                {
                    "paths": sorted({_join(p, q) for p in prefixes for q in paths}),
                    "methods": ann.http_methods(mapping["name"], mapping["args"]) or ["ANY"],
                    "roles": role_list,
                    "security": security,
                    "response_body": bool(body),
                    "views": [] if body else views,
                    "redirects": redirects,
                },
            )
        if "Scheduled" in anns:
            add("scheduled", m, {"trigger": anns["Scheduled"]["args"], "source": "annotation"})
        for name in MESSAGE_ANNOTATIONS & anns.keys():
            add("message", m, {"annotation": name, "args": anns[name]["args"]})
        inherits = owner.attrs.get("inherits", []) if owner else []
        if "EventListener" in anns or (
            m.name == "onApplicationEvent" and any("ApplicationListener" in i for i in inherits)
        ):
            event = next((p["type"] for p in m.attrs["params"]), None)
            add("event", m, {"event_type": event})
        if m.name in {"execute", "notify"} and any(i.endswith(WORKFLOW_TYPES) for i in inherits):
            add("workflow", m, {"interface": [i for i in inherits if i.endswith(WORKFLOW_TYPES)]})


def _secured_roles(annotations: list[dict]) -> set[str]:
    out: set[str] = set()
    for a in annotations:
        if a["name"] in {"Secured", "RolesAllowed"}:
            out.update(v for v in a["args"].get("value", []) if not v.startswith("{"))
    return out


def _returned_literal(code: str) -> str | None:
    m = re.match(r'\s*return\s+"((?:[^"\\]|\\.)*)"', code)
    return m.group(1) if m else None


def _join(prefix: str, path: str) -> str:
    if not prefix:
        return path if path.startswith("/") or not path else "/" + path
    return "/" + "/".join(p.strip("/") for p in (prefix, path) if p.strip("/"))
