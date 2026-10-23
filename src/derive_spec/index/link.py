"""Cross-layer linking: joins the symbols, entry points and edges that Joern and the extractors produce.

Rules (each edge carries ``kind``/``confidence``/``reason``):
- XML DI pruning: ``<bean id="paymentGateway" class="…CardGateway"/>`` picks the wired implementation out of
  Joern's class-hierarchy dispatch candidates (field name → bean id, else single impl, else stays ambiguous)
- view links: http entry ``views`` → ``view:<name>``; JS ``ajax_calls`` and form ``posts_to`` → the http entry
- security: ``intercept-url`` ant patterns → http entries (``secures``; merged into the entry's roles)
- procedures: ``createNamedStoredProcedureQuery("x")`` → ``@NamedStoredProcedureQuery`` → ``sql:procedure:X``
- properties: ``@Value`` fields → ``prop:<key>`` (``reads_property``)
- batch: chunk/tasklet refs → bean → class → the Tasklet/Processor/Writer method (``runs_step``)
- DI pruning above XML: ``@Qualifier`` picks the named bean, ``@Primary`` wins unqualified injections,
  ``@Profile``'d implementations are conditional (demoted unless explicitly qualified)
- events: ``publishEvent(new FooEvent())`` → ``@EventListener`` methods taking ``FooEvent`` (``notifies``)
- workflow: BPMN service tasks → the delegate's ``execute`` (``delegates``; activiti:class or delegateExpression)
- data sinks: Spring Data repository calls and QueryDSL ``Q*`` usages → ``touches_table`` on the entity's table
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


def _profile_names(t: Symbol) -> list[str]:
    for a in t.attrs.get("annotations", []):
        if a["name"] == "Profile":
            return [str(v) for v in a.get("args", {}).get("value", [])]
    return []


def _first_arg(annotations: list[dict], name: str) -> str | None:
    for a in annotations or []:
        if a["name"] == name:
            vals = a.get("args", {}).get("value") or []
            if vals:
                return vals[0]
    return None


WIRED_CONFIDENCE = 0.95  # a dispatch candidate selected by Spring wiring; the other candidates drop to 0.05
_SPRING_DATA = ("JpaRepository", "CrudRepository", "PagingAndSortingRepository", "JpaSpecificationExecutor")
_WRITE_CALLS = {"save", "saveAll", "saveAndFlush", "delete", "deleteAll", "deleteById", "persist", "merge"}
_QCLASS = re.compile(r"\bQ([A-Z]\w*)\.[a-z_]\w*")
_PUBLISH_NEW = re.compile(r"new\s+([A-Z]\w*)\s*\(")


def link(idx: Index, source_root=None) -> Index:
    by_id = {s.id: s for s in idx.symbols}
    http_entries = [e for e in idx.entrypoints if e.kind == "http"]

    # 1. Dependency injection pruning -------------------------------------------------------------
    # Joern links an interface call to every implementation ("dispatch to" edges). One wired bean wins,
    # in this order: XML/annotation bean named after the field → @Qualifier → @Primary → the only
    # non-@Profile'd implementation. Losers drop to 0.05 ("class-hierarchy candidate, not the wired bean").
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
    by_id_all = {s.id: s for s in idx.symbols}

    def _owner_type(symbol_id: str) -> str | None:
        """A method's owning type — lambdas sit under their enclosing method, so climb the parent chain."""
        sym = by_id_all.get(symbol_id)
        while sym is not None and sym.parent and sym.kind in ("method", "lambda", "constructor"):
            sym = by_id_all.get(sym.parent)
        return sym.id if sym else None

    type_by_method = {s.id: _owner_type(s.id) for s in idx.symbols if s.id.startswith("java:method:")}
    profiles: dict[str, set[str]] = {
        t.attrs["full_name"]: set(_profile_names(t))
        for t in java_types.values()
        if t.attrs.get("full_name") and _profile_names(t)
    }

    def _bean_class(name: str) -> Symbol | None:
        bean = beans.get(name)
        if bean is None:
            return None
        if bean.attrs.get("class"):
            return java_types.get(bean.attrs["class"])
        return bean if bean.id in {t.id for t in java_types.values()} else None

    # Class hierarchies dispatch to overrides too: candidates of an injection typed as class C are C plus
    # C's transitive subclasses; when C is concrete the runtime instance is C itself.
    children_map: dict[str, list[str]] = {}
    for t in java_types.values():
        for parent in t.attrs.get("inherits", []):
            children_map.setdefault(parent, []).append(t.attrs["full_name"])

    def _closure(fn: str) -> list[str]:
        out: list[str] = []
        frontier = [fn]
        seen = set(frontier)
        while frontier:
            for child in children_map.get(frontier.pop(), []):
                if child not in seen:
                    seen.add(child)
                    out.append(child)
                    frontier.append(child)
        return out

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
        declared_type = java_types.get(iface)
        declared_is_class = declared_type is not None and declared_type.kind == "class"
        if declared_is_class:
            # a class-typed injection dispatches to itself plus its transitive subclass overrides
            impls_all = [declared_type] + [java_types[c] for c in _closure(iface) if c in java_types]
        else:
            impls_all = [t for t in java_types.values() if iface in t.attrs.get("inherits", [])]
        impls = [t for t in impls_all if not profiles.get(t.attrs.get("full_name"))]
        conditional = [t for t in impls_all if profiles.get(t.attrs.get("full_name"))]

        wired: Symbol | None = None
        wired_reason = ""
        qualifier = _first_arg(field_sym.attrs.get("annotations") if field_sym else [], "Qualifier")
        if field_name and field_name in beans:
            wired = _bean_class(field_name)
            if wired:
                wired_reason = f"wired bean {field_name} ({beans[field_name].file}:{beans[field_name].start})"
        if wired is None and qualifier:
            wired = _bean_class(qualifier)
            if wired:
                cond = profiles.get(wired.attrs.get("full_name"))
                wired_reason = f"@Qualifier({qualifier})" + (f", conditional {sorted(cond)}" if cond else "")
        if wired is None:
            primaries = [
                t for t in impls if any(a["name"] == "Primary" for a in t.attrs.get("annotations", []))
            ]
            if len(primaries) == 1:
                wired = primaries[0]
                wired_reason = f"@Primary {wired.name}"
        if (
            wired is None
            and declared_is_class
            and "ABSTRACT" not in declared_type.attrs.get("modifiers", [])
            and len(impls_all) > 1
        ):
            # concrete declared class with subclasses: the runtime instance is the declared type itself
            wired = declared_type
            wired_reason = f"concrete injected type {declared_type.name}"
        if wired is None and len(impls) == 1:
            wired = impls[0]
            wired_reason = "single implementation"
        if wired is None and conditional and not impls:
            impls = conditional  # only conditional candidates exist; leave them ambiguous
        for edge in idx.edges:
            if edge.kind != "calls" or "dispatch to" not in edge.reason:
                continue
            if type_by_method.get(edge.src) != inj.src:
                continue  # an injection resolves only its own class's dispatch candidates
            dst_fn = edge.dst[len("java:method:") :]
            concrete = next(
                (t for t in impls_all if dst_fn.startswith(t.attrs.get("full_name", "") + ".")), None
            )
            if concrete is None:
                continue
            if wired and concrete is wired:
                edge.confidence = WIRED_CONFIDENCE
                edge.reason = wired_reason
            elif wired and concrete is not wired:
                edge.confidence = 0.05
                edge.reason = (
                    f"override candidate; runtime instance is the injected type ({wired.name})"
                    if wired_reason.startswith("concrete injected type")
                    else "class-hierarchy candidate, not the wired bean"
                )
            elif concrete in conditional:
                edge.confidence = 0.05
                edge.reason = (
                    f"conditional implementation (@Profile {sorted(profiles[concrete.attrs['full_name']])})"
                )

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

    # 7. Application events -------------------------------------------------------------------------
    # publishEvent(new FooEvent(...)) reaches every @EventListener method whose parameter is a FooEvent.
    listeners: dict[str, list[str]] = {}  # event simple name -> listener method symbol ids
    for e in idx.entrypoints:
        if e.kind == "event" and e.attrs.get("event_type"):
            listeners.setdefault(e.attrs["event_type"].rsplit(".", 1)[-1], []).append(e.symbol)
    java_method_syms = [s for s in idx.symbols if s.id.startswith("java:method:")]
    for m in java_method_syms:
        unit = idx.units.get(m.id, {})
        for call in unit.get("calls", []):
            if call.get("name") != "publishEvent":
                continue
            match = _PUBLISH_NEW.search(call.get("code", "") or "")
            if not match:
                continue
            for dst in listeners.get(match.group(1), []):
                new_edges.append(
                    Edge(
                        src=m.id,
                        dst=dst,
                        kind="notifies",
                        confidence=0.9,
                        reason=f"publishEvent(new {match.group(1)}(…))",
                        file=m.file,
                        line=call.get("line"),
                    )
                )

    # 8. Activiti workflow delegates ------------------------------------------------------------------
    for s in idx.symbols:
        if s.kind != "process":
            continue
        for task in s.attrs.get("service_tasks", []):
            cls: Symbol | None = None
            if task.get("class"):
                cls = java_types.get(task["class"])
                ref = f"activiti:class {task['class']}"
            elif task.get("delegate"):
                cls = _bean_class(task["delegate"])
                ref = f"delegateExpression ${{{task['delegate']}}}"
            if cls is None:
                continue
            for m in idx.symbols:
                if m.parent == cls.id and m.kind == "method" and m.name == "execute":
                    new_edges.append(
                        Edge(
                            src=s.id,
                            dst=m.id,
                            kind="delegates",
                            confidence=0.95,
                            reason=f"{ref} (task {task.get('id')})",
                            file=s.file,
                            line=task.get("line", s.start),
                        )
                    )

    # 9. Data sinks: Spring Data repositories and QueryDSL ----------------------------------------------
    # A call on XRepository (extends JpaRepository/CrudRepository/…) touches entity X's table; a QueryDSL
    # Q-class reference `QOrder.order` does the same. Edges land on sql:table:<NAME> when the DDL was
    # indexed, else on the entity type symbol.
    repos: dict[str, str] = {}  # repository type full name -> entity simple name
    for t in java_types.values():
        if (
            t.kind == "interface"
            and t.name.endswith("Repository")
            and any(i.endswith(_SPRING_DATA) for i in t.attrs.get("inherits", []))
        ):
            repos[t.attrs["full_name"]] = t.name[: -len("Repository")]
    entity_by_name = {t.name: t for t in java_types.values()}

    def _table_target(entity: str) -> str | None:
        ent = entity_by_name.get(entity)
        if ent is not None and ent.attrs.get("table"):
            if f"sql:table:{str(ent.attrs['table']).upper()}" in by_id:
                return f"sql:table:{str(ent.attrs['table']).upper()}"
            return ent.id
        return None

    def _touch(m: Symbol, call: dict, entity: str, how: str) -> None:
        target = _table_target(entity)
        if target is None:
            return
        write = "write" if call.get("name") in _WRITE_CALLS else "read"
        new_edges.append(
            Edge(
                src=m.id,
                dst=target,
                kind="touches_table",
                confidence=0.8,
                reason=f"{how} → {entity} ({write})",
                file=m.file,
                line=call.get("line"),
            )
        )

    for m in java_method_syms:
        unit = idx.units.get(m.id, {})
        for call in unit.get("calls", []):
            receiver = call.get("receiver") or ""
            if receiver in repos:
                _touch(m, call, repos[receiver], f"{receiver.rsplit('.', 1)[-1]}.{call.get('name')}")
            for qclass in _QCLASS.findall(call.get("code", "") or ""):
                _touch(m, call, qclass, f"QueryDSL Q{qclass}")

    # 9b. QueryDSL needs source: `QOrder order = QOrder.order` is a local assignment, invisible to unit
    # calls. Scan method bodies, but only in files that import a querydsl package.
    if source_root is not None:
        from derive_spec import textio

        q_files = {s.file for s in java_method_syms}
        for file in sorted(q_files):
            text = "\n".join(textio.read_lines(source_root / file))
            if "mysema.query" not in text and "querydsl" not in text:
                continue
            lines = text.split("\n")
            for m in [s for s in java_method_syms if s.file == file]:
                for offset, line in enumerate(lines[m.start - 1 : m.end]):
                    for qclass in _QCLASS.findall(line):
                        _touch(
                            m,
                            {"name": "from", "line": m.start + offset},
                            qclass,
                            f"QueryDSL Q{qclass}",
                        )

    existing = {(e.kind, e.src, e.dst, e.file, e.line) for e in idx.edges}
    for e in new_edges:
        key = (e.kind, e.src, e.dst, e.file, e.line)
        if key not in existing:  # re-linking a saved index must not duplicate edges
            idx.edges.append(e)
            existing.add(key)
    idx._reindex()
    return idx
