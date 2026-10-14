"""Cross-layer linking: joins the symbols, entry points and edges that Joern and the extractors produce.

Rules (each edge carries ``kind``/``confidence``/``reason``):
- XML DI pruning: ``<bean id="paymentGateway" class="…CardGateway"/>`` picks the wired implementation out of
  Joern's class-hierarchy dispatch candidates (field name → bean id, else single impl, else stays ambiguous)
- view links: http entry ``views`` → ``view:<name>``; JS ``ajax_calls`` and form ``posts_to`` → the http entry
- security: ``intercept-url`` ant patterns → http entries (``secures``; merged into the entry's roles)
- procedures: ``createNamedStoredProcedureQuery("x")`` → ``@NamedStoredProcedureQuery`` → ``sql:procedure:X``
- properties: ``@Value`` fields → ``prop:<key>`` (``reads_property``)
- batch: chunk/tasklet refs → bean → class → the Tasklet/Processor/Writer method (``runs_step``)
"""

from __future__ import annotations

import re

from derive_spec.index import Edge, Index, Symbol


def _ant(pattern: str) -> re.Pattern:
    out = []
    for part in pattern.split("/"):
        if not part:
            continue
        if part == "**":
            out.append(r"(?:/.*)?")
        elif "**" in part:
            out.append("/" + part.replace("**", ".*").replace("*", "[^/]*").replace("?", ".")[1:])
        else:
            out.append("/" + re.escape(part).replace(r"\*", "[^/]*").replace(r"\?", "."))
    return re.compile("^" + ("".join(out) or "/") + "$")


def _norm_url(url: str) -> str:
    return "/" + url.split("?")[0].lstrip("/")


def link(idx: Index) -> Index:
    by_id = {s.id: s for s in idx.symbols}
    http_entries = [e for e in idx.entrypoints if e.kind == "http"]

    # 1. XML beans and wiring ---------------------------------------------------------------------
    beans: dict[str, Symbol] = {}
    for s in idx.symbols:
        if s.kind == "bean" and s.attrs.get("class"):
            if s.name:
                beans[s.name] = s
            beans.setdefault(s.attrs["class"], s)
    # annotation-named beans are just as linkable: @Component("importOrderProcessor")
    for s in idx.symbols:
        if s.lang == "java" and s.attrs.get("bean_name"):
            beans[s.attrs["bean_name"]] = s

    java_types = {
        s.attrs.get("full_name"): s
        for s in idx.symbols
        if s.lang == "java" and s.kind in ("class", "interface", "record", "enum")
    }

    injections = [e for e in idx.edges if e.kind == "injects"]
    new_edges: list[Edge] = []
    for inj in injections:
        owner = by_id.get(inj.src)
        field_sym = None  # locate the injected field on the owning type
        if owner:
            for s in idx.symbols:
                if (
                    s.parent == owner.id
                    and s.kind in ("field",)
                    and s.attrs.get("injected")
                    and s.attrs.get("type", "").endswith(inj.dst.split(":", 2)[-1].split(".")[-1])
                ):
                    field_sym = s
        field_name = field_sym.name if field_sym else None
        iface = inj.dst.removeprefix("java:type:")
        impls = [t for t in java_types.values() if iface in t.attrs.get("inherits", [])]
        wired: Symbol | None = None
        if field_name and field_name in beans:
            cls = beans[field_name].attrs.get("class")
            wired = java_types.get(cls) if cls else None
        if wired is None and len(impls) == 1:
            wired = impls[0]
        for edge in idx.edges:
            if edge.kind != "calls" or "dispatch to" not in edge.reason:
                continue
            dst_fn = edge.dst[len("java:method:") :]
            concrete = next((t for t in impls if dst_fn.startswith(t.attrs.get("full_name", "") + ".")), None)
            if concrete is None:
                continue
            if wired and concrete is wired:
                edge.confidence = 0.95
                edge.reason = (
                    f"wired bean {field_name or '?'} ({beans[field_name].file}:{beans[field_name].start})"
                    if field_name
                    else "single implementation"
                )
            elif wired and concrete is not wired:
                edge.confidence = 0.05
                edge.reason = "class-hierarchy candidate, not the wired bean"

    # 2. Views, forms, ajax ------------------------------------------------------------------------
    view_by_name = {s.name: s for s in idx.symbols if s.lang == "view" and s.kind == "view"}
    for e in http_entries:
        for view in e.attrs.get("views", []):
            target = view_by_name.get(view)
            if target:
                new_edges.append(
                    Edge(
                        src=e.symbol,
                        dst=target.id,
                        kind="renders_view",
                        confidence=1.0,
                        reason="returned view name",
                    )
                )

    url_index = {_norm_url(p): e for e in http_entries for p in e.attrs.get("paths", [])}
    for edge in idx.edges:
        if edge.kind in {"posts_to", "ajax_calls"} and edge.dst.startswith("url:"):
            target = url_index.get(_norm_url(edge.dst[len("url:") :]))
            if target:
                edge.dst = target.symbol
                edge.confidence = min(1.0, edge.confidence + 0.05)
                edge.reason += f" → {target.id}"

    # 3. Security rules → endpoints -----------------------------------------------------------------
    rules = [s for s in idx.symbols if s.kind == "intercept_url"]
    for rule in rules:
        ant = _ant(rule.attrs["pattern"])
        method_filter = (rule.attrs.get("method") or "").upper()
        for e in http_entries:
            if any(ant.match(_norm_url(p)) for p in e.attrs.get("paths", [])) and (
                not method_filter
                or method_filter in e.attrs.get("methods", [])
                or "ANY" in e.attrs.get("methods", [])
            ):
                new_edges.append(
                    Edge(
                        src=rule.id,
                        dst=e.symbol,
                        kind="secures",
                        confidence=1.0,
                        reason=rule.attrs["access"],
                        file=rule.file,
                        line=rule.start,
                    )
                )
                if rule.attrs.get("roles"):
                    merged = sorted(set(e.attrs.get("roles", [])) | set(rule.attrs["roles"]))
                    e.attrs["roles"] = merged
                    if rule.attrs["access"] not in e.attrs.get("security", []):
                        e.attrs.setdefault("security", []).append(rule.attrs["access"])

    # 4. Stored procedures ---------------------------------------------------------------------------
    named_procs: dict[str, tuple[str, str]] = {}  # query name -> (procedure name, type id)
    for t in java_types.values():
        for np in t.attrs.get("named_procedures", []):
            if np.get("name") and np.get("procedure"):
                named_procs[np["name"]] = (np["procedure"].upper(), t.id)
    for m in idx.symbols:
        if not m.id.startswith("java:method:"):
            continue
        unit = idx.units.get(m.id, {})
        for call in unit.get("calls", []):
            if call["name"] not in ("createNamedStoredProcedureQuery", "createStoredProcedureQuery"):
                continue
            literal = next(
                (
                    x
                    for x in unit.get("literals", [])
                    if x["line"] == call["line"] and x["code"].startswith('"')
                ),
                None,
            )
            query_name = literal["code"].strip('"') if literal else None
            proc_name = (
                named_procs.get(query_name, (query_name.upper() if query_name else None, None))[0]
                if query_name
                else None
            )
            if proc_name:
                target = f"sql:procedure:{proc_name}"
                new_edges.append(
                    Edge(
                        src=m.id,
                        dst=target,
                        kind="invokes_procedure",
                        confidence=1.0 if query_name in named_procs else 0.7,
                        reason=f'{call["name"]}("{query_name}")',
                        file=m.file,
                        line=call["line"],
                    )
                )

    # 5. Properties ------------------------------------------------------------------------------------
    for s in idx.symbols:
        if s.lang == "java" and s.kind in ("field", "constant") and s.attrs.get("property"):
            prop = by_id.get(f"prop:{s.attrs['property']}")
            if prop:
                new_edges.append(
                    Edge(
                        src=s.id,
                        dst=prop.id,
                        kind="reads_property",
                        confidence=1.0,
                        reason=f"@Value(${{{s.attrs['property']}}})",
                        file=s.file,
                        line=s.start,
                    )
                )

    # 6. Batch jobs --------------------------------------------------------------------------------------
    for s in idx.symbols:
        if s.kind != "step":
            continue
        for role, ref in (s.attrs.get("refs") or {}).items():
            if role == "commit_interval":
                continue
            bean = beans.get(ref)
            if not bean:
                continue
            # XML beans know their class; annotation-named "beans" are the class symbol itself.
            cls = (
                java_types.get(bean.attrs["class"])
                if bean.attrs.get("class")
                else (bean if bean.id in {t.id for t in java_types.values()} else None)
            )
            if not cls:
                continue
            methods = [
                m
                for m in idx.symbols
                if m.parent == cls.id
                and m.kind == "method"
                and m.name in {"process", "read", "write", "execute"}
            ]
            for m in methods:
                new_edges.append(
                    Edge(
                        src=s.id,
                        dst=m.id,
                        kind="runs_step",
                        confidence=0.95,
                        reason=f"{role} bean {ref}",
                        file=s.file,
                        line=s.start,
                    )
                )

    existing = {(e.kind, e.src, e.dst, e.file, e.line) for e in idx.edges}
    for e in new_edges:
        key = (e.kind, e.src, e.dst, e.file, e.line)
        if key not in existing:  # re-linking a saved index must not duplicate edges
            idx.edges.append(e)
            existing.add(key)
    idx._reindex()
    return idx
