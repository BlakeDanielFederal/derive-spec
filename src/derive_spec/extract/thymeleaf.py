"""Thymeleaf views (``th:*`` / ``sec:authorize``): the server's UI rules, in one indexable layer.

A view is a symbol (``view:<name>``); every element carrying an ``id`` is a child symbol
(``view:<name>#<id>``). Facts that carry behavior:
- ``th:action`` / form ``action``: where the form posts (``posts_to`` edge, dst ``url:<path>``)
- ``sec:authorize``: roles allowed to see the element
- ``th:if`` / ``th:unless``: view-side condition
- input ``max``/``min``/``required``/``pattern``/``maxlength``: client-side validation
- ``onclick``: client handler names (the JS functions the index links back into the view)

Only files that actually use Thymeleaf or the security dialect are kept.
"""

from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path

from derive_spec import textio
from derive_spec.index import Edge, Index, Symbol

_URL = "@{"
_VALIDATION = {"required", "min", "max", "pattern", "maxlength", "minlength", "step"}
_SEC_ROLES = __import__("re").compile(r"hasRole\('([^']+)'\)|hasAnyRole\(([^)]*)\)")


def _roles(expr: str) -> list[str]:
    out: list[str] = []
    for m in _SEC_ROLES.finditer(expr):
        if m.group(1):
            out.append(m.group(1))
        elif m.group(2):
            import re as _re

            out.extend(_re.findall(r"'([^']+)'", m.group(2)))
    return out


class _Builder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[Symbol] = []  # open elements with ids
        self.view_attrs: dict = {"uses_thymeleaf": False, "forms": [], "scripts": []}
        self.elements: list[Symbol] = []
        self.idx: Index | None = None
        self.rel = ""
        self.view_name = ""

    def handle_starttag(self, tag: str, attrs_in: list[tuple[str, str | None]]) -> None:
        line, _ = self.getpos()
        attrs = {k.lower(): (v or "") for k, v in attrs_in}
        facts: dict = {}
        roles_expr = attrs.get("sec:authorize", "")
        if roles_expr:
            facts["roles"] = _roles(roles_expr)
            facts["authorize"] = roles_expr
        for k in ("th:if", "th:unless"):
            if attrs.get(k):
                facts.setdefault("conditions", []).append(attrs[k])
        action = attrs.get("th:action") or (attrs.get("action") if tag == "form" else None)
        if tag == "form" and action:
            facts["action"] = action
            facts["method"] = (attrs.get("method") or "get").upper()
            self.view_attrs["forms"].append(
                {"action": action, "method": facts["method"], "line": line, "id": attrs.get("id")}
            )
        if tag in {"input", "select", "textarea"}:
            rules = {
                k: (attrs[k] or True)
                for k in _VALIDATION
                if k in attrs or (k in ("required",) and "required" in attrs)
            }
            if attrs.get("type") in {"email", "number", "url", "date", "tel"}:
                rules["type"] = attrs["type"]
            if rules:
                facts["validation"] = rules
        if attrs.get("onclick"):
            facts["onclick"] = attrs["onclick"]
        if tag == "script" and attrs.get("th:src"):
            self.view_attrs["scripts"].append(attrs["th:src"])
        if attrs.get("th:fragment"):
            facts["fragment"] = attrs["th:fragment"]
        for k in ("th:replace", "th:insert", "th:include"):
            if attrs.get(k):
                facts.setdefault("includes", []).append(attrs[k])
        eid = attrs.get("id")
        if eid or facts:
            sym = Symbol(
                id=f"view:{self.view_name}#{eid or f'L{line}'}",
                file=self.rel,
                lang="view",
                kind="element",
                name=eid or f"{tag}@L{line}",
                start=line,
                end=line,
                names=[f"view:{self.view_name}#{eid}"] if eid else [],
                parent=self.stack[-1].id if self.stack else f"view:{self.view_name}",
                attrs={"tag": tag, **facts},
            )
            self.elements.append(sym)
            if eid:
                self.stack.append(sym)
        if self.view_attrs["uses_thymeleaf"] is False and any(k.startswith(("th:", "sec:")) for k in attrs):
            self.view_attrs["uses_thymeleaf"] = True

    def handle_endtag(self, tag: str) -> None:
        line, _ = self.getpos()
        while self.stack:
            top = self.stack.pop()
            top.end = max(top.start, line)
            if top.attrs.get("tag") == tag:
                break


def extract(path: Path, rel: str) -> Index | None:
    if path.suffix.lower() not in (".html", ".htm"):
        return None
    text = textio.read_text(path)
    if "th:" not in text and "sec:authorize" not in text:
        return None
    idx = Index(
        files={
            rel: {
                "lang": "view",
                "sha256": textio.sha256_file(path),
                "lines": len(text.splitlines()),
                "encoding": textio.encoding_of(path),
            }
        }
    )
    view_name = path.stem
    b = _Builder()
    b.rel, b.view_name, b.idx = rel, view_name, idx
    b.feed(text)
    b.close()
    total = idx.files[rel]["lines"]
    view = Symbol(
        id=f"view:{view_name}",
        file=rel,
        lang="view",
        kind="view",
        name=view_name,
        start=1,
        end=total,
        names=[f"view:{view_name}", view_name],
        attrs=b.view_attrs,
    )
    idx.symbols.append(view)
    idx.symbols.extend(b.elements)
    for form in b.view_attrs["forms"]:
        action = form["action"]
        if _URL in action:
            url = action.split(_URL, 1)[1].rstrip("}").strip()
            idx.edges.append(
                Edge(
                    src=f"view:{view_name}#{form['id']}" if form.get("id") else view.id,
                    dst=f"url:{url}",
                    kind="posts_to",
                    confidence=0.95,
                    reason=f"form th:action=@{form['action']}",
                    file=rel,
                    line=form["line"],
                )
            )
    idx._reindex()
    return idx
