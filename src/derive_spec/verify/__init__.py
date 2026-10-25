"""Statement verifier: rejects anything the code cannot support.

Checks (Phase 1 core; Phase 4 adds E_OUT_OF_CONTEXT, W_EVIDENCE_OVERLAP, E_BUNDLE_STALE, E_RETRY_EXHAUSTED):

.. list-table::
   :stub-columns: 0

   E_SCHEMA — input does not satisfy the SpecStatements schema
   E_FILE_MISSING / E_RANGE — cited file or line span does not exist
   E_ANCHOR_NOT_FOUND — an anchor is not verbatim text inside the cited range (whitespace-normalized)
   E_SYMBOL_MISMATCH — the span is not inside the claimed method/element (per the index's symbol grammar)
   E_LITERAL_UNGROUNDED — a quoted string or number in requirement/scenarios does not appear in the cited
   code, in a resolved constant's value, or in a property the code reads
   E_PLACEMENT — module/feature package is not in the architecture map (or is an unapproved proposal)
   E_DUP_ID / E_DUP_TITLE / E_NO_SHALL / E_PURPOSE_LEN, W_SCENARIO_SHAPE
   W_IMPL_DETAIL — the requirement or a scenario is written in legacy mechanics (a .do URL, Class#method,
   an Enum.CONSTANT, transaction propagation, a wrapper class or DTO, DataTables request parameters)
   instead of domain language; the identifier belongs in the evidence, not the requirement
   W_FLOW_UNPROVEN — a reads/writes claim names an entity the cited code has no known path to (only
   fires when the index positively knows what the cited code touches: SQL unit reads/writes,
   invokes_procedure targets, touches_table edges)
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

from derive_spec import schemas, textio
from derive_spec.archmap import ArchMap
from derive_spec.findings import Finding, error, warn
from derive_spec.index import Index, Symbol

SHALL = re.compile(r"\b(SHALL|MUST)\b")
_STRING_LIT = re.compile('(?m)"([^"\n]+)"')  # only double quotes: apostrophes in prose ("order's") pair badly
_NUMBER = re.compile(r"[-+]?\b\d[\d_]*(?:\.\d+)?[lLfFdD]?\b")
_CONST_REF = re.compile(r"\b([A-Z]\w*)[.#]([A-Z][\w]*)\b")
_PROP_REF = re.compile(r"\$\{([^}:]+)")
_IMPL_DETAIL = {
    "legacy URL": re.compile(r"/[\w/{}.-]*\.do\b"),
    "Class#method": re.compile(r"\b[A-Z]\w+#\w+"),
    "enum or constant reference": re.compile(r"\b[A-Z][a-z]\w*\.[A-Z][A-Z0-9_]{2,}\b"),
    "code constant": re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b"),
    "camelCase identifier": re.compile(r"\b[a-z]{2,}(?:[A-Z][a-z0-9]+)+\b"),
    "message key": re.compile(r"\b[a-z]{3,}(?:\.[a-z]{3,})+\b"),
    "null literal": re.compile(r"\bnulls?\b"),
    "transport detail": re.compile(
        r"\bas JSON\b|\bJSON (?:body|response)\b|application/json|\bHTTP (?:GET|POST|PUT|DELETE)\b"
    ),
    "transaction mechanics": re.compile(r"REQUIRES_NEW|\bpropagation\b|transaction ?manager", re.I),
    "wrapper class": re.compile(
        r"\b(MessageBean|BeanUtils|ResponseEntity|ModelAndView|HttpServletRequest|JPAQuery|EntityManager|"
        r"\w+DTO)\b"
    ),
    "DataTables parameter": re.compile(
        r"search\[value\]|order\[\d+\]|columns\[\d+\]|records(?:Total|Filtered)"
    ),
}


def verify_document(
    doc: dict[str, Any],
    *,
    index: Index,
    source_root: Path,
    archmap: ArchMap | None = None,
    input_name: str = "<input>",
) -> list[Finding]:
    findings: list[Finding] = [
        error("E_SCHEMA", msg, pointer=ptr) for ptr, msg in schemas.errors(schemas.SPEC_STATEMENTS, doc)
    ]
    if findings:
        return findings  # shape is broken; nothing else is reliable

    packages = {(p["module"], p["feature_package"]): p for p in doc["packages"]}
    for p in doc["packages"]:
        purpose = p.get("purpose") or ""
        if purpose.strip().upper().startswith(("TBD", "TODO")) or len(purpose) < 50 or len(purpose) > 400:
            findings.append(
                error(
                    "E_PURPOSE_LEN",
                    "purpose must be 50–400 characters and not TBD (OpenSpec strict rule)",
                    element=f"{p['module']}/{p['feature_package']}",
                    pointer=None,
                )
            )

    seen_ids: dict[str, str] = {}
    for st in doc["statements"]:
        sid = st["id"]
        loc = f"{st['module']}/{st['feature_package']}"
        if sid in seen_ids:
            findings.append(error("E_DUP_ID", "id already used by another statement", element=sid))
        seen_ids[sid] = loc
        titles = [
            other["title"]
            for other in doc["statements"]
            if other is not st
            and (other["module"], other["feature_package"]) == (st["module"], st["feature_package"])
            and other["title"] == st["title"]
        ]
        if titles:
            findings.append(error("E_DUP_TITLE", f"title duplicated within {loc}", element=sid))
        if not SHALL.search(st["requirement"]):
            findings.append(error("E_NO_SHALL", "requirement body must use SHALL or MUST", element=sid))
        if (st["module"], st["feature_package"]) not in packages:
            findings.append(
                error(
                    "E_SCHEMA",
                    f"statement files under {loc}, but no packages[] entry for it",
                    element=sid,
                )
            )
        findings.extend(_verify_scenarios(st))
        findings.extend(_verify_evidence(st, index, source_root))
        findings.extend(_verify_literals(st, index, source_root))
        findings.extend(_verify_comment_only(st, source_root))
        findings.extend(_verify_flows(st, index))
        findings.extend(_verify_impl_detail(st))
        if archmap is not None:
            findings.extend(_verify_placement(st, archmap))
    return findings


def _verify_scenarios(st: dict[str, Any]) -> list[Finding]:
    out: list[Finding] = []
    for sc in st["scenarios"]:
        first_t = sc["then"].strip().lower()
        if first_t.startswith(("when ", "if ")):
            out.append(
                warn(
                    "W_SCENARIO_SHAPE",
                    "the THEN field starts with a condition; WHEN/THEN look swapped or misshapen",
                    element=st["id"],
                )
            )
        if len(sc["name"]) > 100:
            out.append(warn("W_SCENARIO_SHAPE", "scenario name is over 100 characters", element=st["id"]))
        for field in ("when", "then"):
            if len(sc[field]) > 400:
                out.append(
                    warn("W_SCENARIO_SHAPE", f"scenario {field} is over 400 characters", element=st["id"])
                )
    return out


def _range_lines(
    index: Index, source_root: Path, file: str, start: int, end: int
) -> tuple[list[str] | None, str]:
    """(source lines, range text) for a citation; lines=None when the file is unknown."""
    lines: list[str] | None = None
    if (source_root / file).exists():
        lines = textio.read_lines(source_root / file)
    if lines is None:
        return None, ""
    return lines, textio.line_range_text(lines, start, end)


def _verify_evidence(st: dict[str, Any], index: Index, source_root: Path) -> list[Finding]:
    out: list[Finding] = []
    for i, ev in enumerate(st["evidence"]):
        elem = st["id"]
        pointer = f"$.statements[{st['id']}].evidence[{i}]"
        file = ev["file"]
        if not (source_root / file).exists():  # indexed files too: a wrong source root must not crash
            out.append(
                error(
                    "E_FILE_MISSING",
                    f"{file} does not exist in the source root ({source_root})",
                    element=elem,
                    pointer=pointer,
                )
            )
            continue
        lines, range_text = _range_lines(index, source_root, file, ev["start_line"], ev["end_line"])
        assert lines is not None
        if ev["start_line"] > ev["end_line"] or ev["end_line"] > len(lines):
            out.append(
                error(
                    "E_RANGE",
                    f"{ev['start_line']}..{ev['end_line']} outside {file} (1..{len(lines)})",
                    element=elem,
                    path=file,
                    line=ev["start_line"],
                )
            )
            continue
        norm_range = textio.normalize_ws(range_text)
        norm_anchors = [textio.normalize_ws(a) for a in ev["anchors"]]
        for anchor in norm_anchors:
            if anchor not in norm_range:
                out.append(
                    error(
                        "E_ANCHOR_NOT_FOUND",
                        f"anchor {anchor[:60]!r} not found verbatim in {file}:{ev['start_line']}-{ev['end_line']}",
                        element=elem,
                        path=file,
                        line=ev["start_line"],
                    )
                )
        out.extend(_verify_symbol(st, ev, index))
    return out


def _verify_symbol(st: dict[str, Any], ev: dict[str, Any], index: Index) -> list[Finding]:
    elem = st["id"]
    file, start, end = ev["file"], ev["start_line"], ev["end_line"]
    claimed = ev["symbol"].strip()
    candidates = index.resolve(file, claimed)
    if candidates:
        if any(s.contains(start, end) for s in candidates):
            return []
        spans = "; ".join(f"{s.names[0] if s.names else s.id} L{s.start}-{s.end}" for s in candidates)
        return [
            error(
                "E_SYMBOL_MISMATCH",
                f"{start}..{end} is not inside {claimed} ({spans})",
                element=elem,
                path=file,
                line=start,
            )
        ]
    # Nothing by that name: the claim may point at a lambda/init/field that has no evidence name, in which
    # case the enclosing named symbol must be the claimed one.
    inner = index.innermost(file, start, end)
    while inner is not None and inner.kind in ("lambda", "static_init"):
        inner = index.symbol(inner.parent) if inner.parent else None
    if inner is not None and claimed in inner.names and inner.contains(start, end):
        return []
    found = f"; enclosing symbol is {inner.names[0] if inner and inner.names else '(none)'}"
    return [
        error(
            "E_SYMBOL_MISMATCH",
            f"no symbol named {claimed!r} in {file}{found}",
            element=elem,
            path=file,
            line=start,
        )
    ]


def _literals(text: str) -> tuple[list[str], list[str]]:
    strings = list(_STRING_LIT.findall(text))
    numbers: list[str] = []
    for m in _NUMBER.finditer(text):
        num = m.group(0).replace("_", "").rstrip("lLfFdD").lstrip("+")
        numbers.append(num.lstrip("-"))
    return strings, numbers


def _grounding_text(st: dict[str, Any], index: Index, source_root: Path) -> str:
    """Normalized text a statement is allowed to quote from: cited ranges plus the value of any constant,
    property or member the citation names outright."""
    parts: list[str] = []
    for ev in st["evidence"]:
        lines, range_text = _range_lines(index, source_root, ev["file"], ev["start_line"], ev["end_line"])
        if lines:
            parts.append(range_text)
    symbols: list[Symbol] = []
    for ev in st["evidence"]:
        symbols.extend(index.resolve(ev["file"], ev["symbol"]))
    for sym in symbols:
        value = sym.attrs.get("value")
        if isinstance(value, str):
            parts.append(value)
    for ev in st["evidence"]:
        _, range_text = _range_lines(index, source_root, ev["file"], ev["start_line"], ev["end_line"])
        for cls, field in _CONST_REF.findall(range_text):
            for s in index.symbols:
                if (
                    s.kind in ("constant", "field")
                    and s.names
                    and s.names[0] == f"{cls}.{field}"
                    and isinstance(s.attrs.get("value"), str)
                ):
                    parts.append(s.attrs["value"])
        for key in _PROP_REF.findall(range_text):
            prop = next((s for s in index.symbols if s.id == f"prop:{key}"), None)
            if prop is not None:
                parts.append(prop.attrs.get("value", ""))
    return normalize_text(" ".join(parts))


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return textio.normalize_ws(text)


def _verify_literals(st: dict[str, Any], index: Index, source_root: Path) -> list[Finding]:
    texts = [st["requirement"]] + [f"{sc['when']} {sc['then']}" for sc in st["scenarios"]]
    return _ungrounded(" ".join(texts), st, index, source_root)


# Rule-card fields that state facts about the code (``example`` is illustrative and never grounded).
GROUNDED_CARD_FIELDS = ("parameters", "edge_cases", "suspected_defect")


def verify_card_literals(
    st: dict[str, Any], card: dict[str, Any], index: Index, source_root: Path
) -> list[Finding]:
    """E_LITERAL_UNGROUNDED for quoted strings and numbers in a draft's rule card that the statement's own
    evidence does not hold, naming the card field (``card`` is the draft; ``st`` the statement it becomes)."""
    out: list[Finding] = []
    for field in GROUNDED_CARD_FIELDS:
        value = card.get(field)
        if not value:
            continue
        if field == "parameters":
            text = " ".join(f"{p['name']} {p['value']}" for p in value)
        elif isinstance(value, list):
            text = " ".join(value)
        else:
            text = value
        out.extend(_ungrounded(text, st, index, source_root, where=f"rule card {field}: "))
    return out


def _ungrounded(
    text: str, st: dict[str, Any], index: Index, source_root: Path, where: str = ""
) -> list[Finding]:
    strings, numbers = _literals(text)
    if not strings and not numbers:
        return []
    ground = _grounding_text(st, index, source_root)
    out: list[Finding] = []
    for lit in strings:
        if normalize_text(lit) not in ground:
            out.append(
                error(
                    "E_LITERAL_UNGROUNDED",
                    f"{where}quoted string {lit[:60]!r} does not appear in the cited code",
                    element=st["id"],
                )
            )
    for num in numbers:
        if not re.search(rf"(?<![\d.]){re.escape(num)}(?:\.0)?[lLfFdD]?(?![\d.])", ground.replace("_", "")):
            out.append(
                error(
                    "E_LITERAL_UNGROUNDED",
                    f"{where}number {num!r} does not appear in the cited code (constants must be cited directly)",
                    element=st["id"],
                )
            )
    return out


# Comment syntax per file extension: (line-comment prefixes, (block open, block close) or None).
_COMMENT_SYNTAX: dict[str, tuple[tuple[str, ...], tuple[str, str] | None]] = {
    **dict.fromkeys((".java", ".js", ".jsx", ".ts", ".tsx"), (("//",), ("/*", "*/"))),
    **dict.fromkeys((".html", ".htm", ".xhtml", ".xml"), ((), ("<!--", "-->"))),
    ".sql": (("--",), ("/*", "*/")),
    ".properties": (("#", "!"), None),
}


def _comment_or_blank_lines(lines: list[str], suffix: str, upto: int) -> set[int] | None:
    """1-based numbers (≤ ``upto``) of whole lines that are blank or comment, reading block state from the
    file start; ``None`` for a file type with no known comment syntax. A line holding code and a comment is
    code."""
    syntax = _COMMENT_SYNTAX.get(suffix.lower())
    if syntax is None:
        return None
    prefixes, block = syntax
    quiet: set[int] = set()
    in_block = False
    for n, raw in enumerate(lines[:upto], start=1):
        text = raw.strip()
        if in_block:
            close = text.find(block[1])
            if close < 0 or not text[close + len(block[1]) :].strip():
                quiet.add(n)
            in_block = close < 0
            continue
        if not text or (prefixes and text.startswith(prefixes)):
            quiet.add(n)
            continue
        if block and block[0] in text:
            start = text.index(block[0])
            end = text.find(block[1], start + len(block[0]))
            if start == 0 and (end < 0 or not text[end + len(block[1]) :].strip()):
                quiet.add(n)
            in_block = end < 0
    return quiet


def _verify_comment_only(st: dict[str, Any], source_root: Path) -> list[Finding]:
    """W_EVIDENCE_COMMENT_ONLY when every cited line of every evidence range is blank or comment: a comment
    says what someone meant the code to do, not what it does. Unknown file types and unreadable files never
    warn (the evidence checks report those)."""
    for ev in st["evidence"]:
        path = source_root / ev["file"]
        if not path.is_file():
            return []
        quiet = _comment_or_blank_lines(textio.read_lines(path), path.suffix, ev["end_line"])
        if quiet is None or any(n not in quiet for n in range(ev["start_line"], ev["end_line"] + 1)):
            return []
    return [
        warn(
            "W_EVIDENCE_COMMENT_ONLY",
            "every cited line is a comment or blank; cite the code or markup that implements the rule "
            "(a comment says what someone intended, not what the code does)",
            element=st["id"],
        )
    ]


def _verify_impl_detail(st: dict[str, Any]) -> list[Finding]:
    """One W_IMPL_DETAIL per statement naming the legacy-mechanics fragments in it (title included: a
    camelCase entry-point name as the title is the same leak as one in the requirement)."""
    texts = [st.get("title") or "", st["requirement"]] + [
        f"{sc['when']} {sc['then']}" for sc in st["scenarios"]
    ]
    hits: list[str] = []
    for kind, pattern in _IMPL_DETAIL.items():
        found = sorted({m.group(0) for text in texts for m in pattern.finditer(text)})
        if found:
            hits.append(f"{kind}: {', '.join(found[:4])}")
    if not hits:
        return []
    return [
        warn(
            "W_IMPL_DETAIL",
            "written in legacy mechanics — state the behavior in domain terms and keep these in the evidence "
            f"({'; '.join(hits)})",
            element=st["id"],
        )
    ]


def _known_sinks(st: dict[str, Any], index: Index) -> set[str]:
    """Tables/entities the cited code is *known* to touch: SQL units' declared reads/writes, procedures the
    cited methods invoke, and tables reached through Spring Data/QueryDSL edges. Positive knowledge only."""
    sinks: set[str] = set()
    for ev in st["evidence"]:
        for sym in index.resolve(ev["file"], ev["symbol"]):
            if sym.id.startswith("sql:"):
                for t in list(sym.attrs.get("reads", [])) + list(sym.attrs.get("writes", [])):
                    sinks.add(str(t).lower())
                continue
            for e in index.edges:
                if e.src != sym.id:
                    continue
                if e.kind == "touches_table":
                    sinks.add(e.dst.rsplit(":", 1)[-1].rsplit(".", 1)[-1].lower())
                elif e.kind == "invokes_procedure":
                    proc = index.symbol(e.dst)
                    if proc is not None:
                        for t in list(proc.attrs.get("reads", [])) + list(proc.attrs.get("writes", [])):
                            sinks.add(str(t).lower())
    return sinks


def _verify_flows(st: dict[str, Any], index: Index) -> list[Finding]:
    claims = []
    for claim in list(st.get("reads") or []) + list(st.get("writes") or []):
        head = re.split(r"[.\s:(]", str(claim).strip(), maxsplit=1)[0]
        if len(head) >= 4:
            claims.append((str(claim), head.lower()))
    if not claims:
        return []
    sinks = _known_sinks(st, index)
    if not sinks:
        return []  # the index has no opinion (e.g. built --no-flows without SQL/repository links): no warning
    out: list[Finding] = []
    for claim, head in claims:
        if not any(head in sink or (len(sink) >= 4 and sink in head) for sink in sinks):
            out.append(
                warn(
                    "W_FLOW_UNPROVEN",
                    f"reads/writes claim {claim!r} has no known path from the cited code "
                    f"(cited code touches: {', '.join(sorted(sinks)[:8])})",
                    element=st["id"],
                )
            )
    return out


def _verify_placement(st: dict[str, Any], archmap: ArchMap) -> list[Finding]:
    fp = archmap.feature_package(st["module"], st["feature_package"])
    if fp is None:
        known = ", ".join(sorted(p.key for p in archmap.all_feature_packages()))
        return [
            error(
                "E_PLACEMENT",
                f"{st['module']}/{st['feature_package']} is not in the architecture map (known: {known})",
                element=st["id"],
            )
        ]
    if fp.proposed and not fp.approved_by:
        return [
            error(
                "E_PLACEMENT",
                f"{fp.key} is a proposed feature package awaiting approval (archmap approve)",
                element=st["id"],
            )
        ]
    return []
