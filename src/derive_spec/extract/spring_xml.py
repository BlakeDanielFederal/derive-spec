"""Spring XML configuration: beans, component scanning, security URL rules, scheduling, batch jobs, web.xml.

Behavior in legacy Spring apps often lives here rather than in Java: bean wiring that annotation analysis
cannot see, ``intercept-url`` access rules, ``task:scheduled`` triggers, and batch jobs whose JPQL sits in
bean properties.
"""

from __future__ import annotations

from pathlib import Path

from derive_spec import textio
from derive_spec.extract.xmltree import Node, parse_file
from derive_spec.index import EntryPoint, Index, Symbol
from derive_spec.index.java_annotations import roles

SPRING_ROOTS = {"beans"}


def _file_record(path: Path, lang: str) -> dict:
    return {
        "lang": lang,
        "sha256": textio.sha256_file(path),
        "lines": len(textio.read_lines(path)),
        "encoding": textio.encoding_of(path),
    }


def _bean_props(node: Node) -> list[dict]:
    props = []
    for p in node.children:
        if p.tag == "property":
            entry = {"name": p.get("name"), "line": p.line}
            if p.get("ref"):
                entry["ref"] = p.get("ref")
            if p.get("value") is not None:
                entry["value"] = p.get("value")
            inner = p.find("bean")
            if inner is not None:
                entry["bean_class"] = inner.get("class")
            ref = p.find("ref")
            if ref is not None:
                entry["ref"] = ref.get("bean") or ref.get("local")
            props.append(entry)
        elif p.tag == "constructor-arg":
            props.append(
                {
                    "name": f"ctor[{p.get('index') or p.get('name') or len(props)}]",
                    "ref": p.get("ref"),
                    "value": p.get("value"),
                    "line": p.line,
                }
            )
    return props


def extract(path: Path, rel: str) -> Index | None:
    """Index one XML file if it is Spring config or web.xml; ``None`` otherwise."""
    try:
        root = parse_file(path)
    except Exception:  # malformed or non-XML content
        return None
    if root.tag == "web-app":
        return _web_xml(root, path, rel)
    if root.tag not in SPRING_ROOTS:
        return None

    idx = Index(files={rel: _file_record(path, "xml")})
    file_sym = Symbol(
        id=f"xml:file:{rel}",
        file=rel,
        lang="xml",
        kind="config",
        name=Path(rel).name,
        start=1,
        end=idx.files[rel]["lines"],
        names=[Path(rel).name],
        attrs={},
    )
    idx.symbols.append(file_sym)
    imports, scans = [], []

    for node in root.iter():
        if node.tag == "bean" and node.ns.endswith("/beans"):
            bean_id = node.get("id") or (node.get("name") or "").split(",")[0].strip() or None
            names = [f"bean:{bean_id}"] if bean_id else []
            idx.symbols.append(
                Symbol(
                    id=f"xml:bean:{rel}#{bean_id or node.line}",
                    file=rel,
                    lang="xml",
                    kind="bean",
                    name=bean_id or (node.get("class") or "").rsplit(".", 1)[-1],
                    start=node.line,
                    end=node.end,
                    names=names,
                    parent=file_sym.id,
                    attrs={
                        "class": node.get("class"),
                        "parent_bean": node.get("parent"),
                        "properties": _bean_props(node),
                        "abstract": node.get("abstract") == "true",
                    },
                )
            )
        elif node.tag == "component-scan":
            pkgs = [
                p.strip() for p in (node.get("base-package") or "").replace(";", ",").split(",") if p.strip()
            ]
            scans.extend(pkgs)
        elif node.tag == "repositories" and "jpa" in node.ns:
            file_sym.attrs.setdefault("jpa_repositories", []).append(node.get("base-package"))
        elif node.tag == "import":
            imports.append(node.get("resource"))
        elif node.tag == "property-placeholder":
            file_sym.attrs.setdefault("property_files", []).extend(
                p.strip() for p in (node.get("location") or "").split(",") if p.strip()
            )
        elif node.tag == "intercept-url":
            pattern = node.get("pattern") or ""
            access = node.get("access") or ""
            idx.symbols.append(
                Symbol(
                    id=f"xml:intercept-url:{rel}#{node.line}",
                    file=rel,
                    lang="xml",
                    kind="intercept_url",
                    name=pattern,
                    start=node.line,
                    end=node.end,
                    names=[f"intercept-url:{pattern}"],
                    parent=file_sym.id,
                    attrs={
                        "pattern": pattern,
                        "access": access,
                        "method": node.get("method"),
                        "roles": roles(access) or ([access] if access.startswith("ROLE_") else []),
                    },
                )
            )
        elif node.tag == "scheduled" and "task" in node.ns:
            ref, method = node.get("ref"), node.get("method")
            sym = Symbol(
                id=f"xml:scheduled:{rel}#{node.line}",
                file=rel,
                lang="xml",
                kind="scheduled",
                name=f"{ref}.{method}",
                start=node.line,
                end=node.end,
                names=[f"scheduled:{ref}.{method}"],
                parent=file_sym.id,
                attrs={
                    "ref": ref,
                    "method": method,
                    "cron": node.get("cron"),
                    "fixed_delay": node.get("fixed-delay"),
                    "fixed_rate": node.get("fixed-rate"),
                },
            )
            idx.symbols.append(sym)
            idx.entrypoints.append(
                EntryPoint(
                    id=f"scheduled:xml:{ref}.{method}",
                    kind="scheduled",
                    symbol=sym.id,
                    attrs={"source": "xml", **{k: v for k, v in sym.attrs.items() if v}},
                )
            )
        elif node.tag == "job" and "batch" in node.ns:
            job_id = node.get("id")
            job = Symbol(
                id=f"xml:job:{rel}#{job_id}",
                file=rel,
                lang="xml",
                kind="job",
                name=job_id,
                start=node.line,
                end=node.end,
                names=[f"job:{job_id}"],
                parent=file_sym.id,
                attrs={"steps": []},
            )
            idx.symbols.append(job)
            for step in node.iter("step"):
                tasklet = step.find("tasklet")
                chunk = tasklet.find("chunk") if tasklet is not None else None
                refs = {}
                if tasklet is not None and tasklet.get("ref"):
                    refs["tasklet"] = tasklet.get("ref")
                if chunk is not None:
                    refs.update({k: chunk.get(k) for k in ("reader", "processor", "writer") if chunk.get(k)})
                    refs["commit_interval"] = chunk.get("commit-interval")
                job.attrs["steps"].append(step.get("id"))
                idx.symbols.append(
                    Symbol(
                        id=f"xml:step:{rel}#{step.get('id')}",
                        file=rel,
                        lang="xml",
                        kind="step",
                        name=step.get("id"),
                        start=step.line,
                        end=step.end,
                        names=[f"step:{step.get('id')}"],
                        parent=job.id,
                        attrs={"job": job_id, "refs": refs, "next": step.get("next")},
                    )
                )
            idx.entrypoints.append(
                EntryPoint(
                    id=f"batch_job:{job_id}",
                    kind="batch_job",
                    symbol=job.id,
                    attrs={"steps": job.attrs["steps"]},
                )
            )
        elif node.tag == "global-method-security":
            file_sym.attrs["method_security"] = {k.rsplit(" ", 1)[-1]: v for k, v in node.attrs.items()}

    file_sym.attrs.update({"imports": imports, "component_scan": scans})
    idx._reindex()
    return idx


def _web_xml(root: Node, path: Path, rel: str) -> Index:
    idx = Index(files={rel: _file_record(path, "xml")})
    file_sym = Symbol(
        id=f"xml:file:{rel}",
        file=rel,
        lang="xml",
        kind="web_xml",
        name="web.xml",
        start=1,
        end=idx.files[rel]["lines"],
        names=["web.xml"],
        attrs={"servlets": {}, "filters": {}},
    )
    idx.symbols.append(file_sym)
    for node in root.iter():
        if node.tag in {"servlet", "filter"}:
            name = node.findtext(f"{node.tag}-name")
            klass = node.findtext(f"{node.tag}-class")
            params = {
                p.findtext("param-name"): p.findtext("param-value")
                for p in node.children
                if p.tag == "init-param"
            }
            file_sym.attrs[f"{node.tag}s"][name] = {"class": klass, "init": params, "patterns": []}
            idx.symbols.append(
                Symbol(
                    id=f"xml:{node.tag}:{rel}#{name}",
                    file=rel,
                    lang="xml",
                    kind=node.tag,
                    name=name,
                    start=node.line,
                    end=node.end,
                    names=[f"{node.tag}:{name}"],
                    parent=file_sym.id,
                    attrs={"class": klass, "init": params},
                )
            )
        elif node.tag in {"servlet-mapping", "filter-mapping"}:
            kind = node.tag.split("-")[0]
            name = node.findtext(f"{kind}-name")
            patterns = [c.text.strip() for c in node.children if c.tag == "url-pattern"]
            file_sym.attrs[f"{kind}s"].setdefault(name, {"patterns": []})["patterns"].extend(patterns)
        elif node.tag == "context-param":
            file_sym.attrs.setdefault("context", {})[node.findtext("param-name")] = node.findtext(
                "param-value"
            )
    idx._reindex()
    return idx
