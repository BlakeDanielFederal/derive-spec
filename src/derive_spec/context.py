"""Context bundles: the bounded slice a drafter is allowed to see and cite.

A bundle holds, for one entry point: the assignment, the call tree over the linked index (depth- and
confidence-bounded), per-method numbered source (full when it fits, otherwise control lines ±2 within the
character budget), the security/view/procedure facts linked to the entry, the literal table, data flows,
grounding links (constant/enum declarations and message-property texts the shown code references), and an
``existing_statements`` digest (nearby verified statements the drafter must keep/revise/retire).

``coverage`` is what the verifier later enforces: every cited evidence range must lie inside a cited window.

Budget order is (call depth + accessor penalty): trivial getters/setters count as two depths deeper, so real
depth-1 helpers are shown in full before accessors and deep utility code. ``context expand`` materializes the
requested method/window's source into the bundle (not just a coverage window). ``render_text`` produces the
compact text form a shell-only drafter reads; the JSON form is the storage/submission contract.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from derive_spec import textio
from derive_spec.config import ProjectConfig
from derive_spec.index import Edge, Index, Symbol
from derive_spec.index.link import WIRED_CONFIDENCE
from derive_spec.store import Ledger, load_doc, priority_of, rule_card_of
from derive_spec.workspace import Workspace, atomic_write_json, read_json

CALL_CONFIDENCE_MIN = 0.5
MAX_DEPTH = 6
ACCESSOR_PENALTY = 2
EXPAND_PAD = 25
TRIM_PAD = 2
BUNDLE_VERSION = 3
STUB_DEPTH_DEFAULT = 2

_CONST_REF = re.compile(r"\b([A-Z]\w*)\.([A-Z][\w]*)\b")
_BARE_CONST = re.compile(r"\b[A-Z][A-Z0-9_]{2,}\b")
_ACCESSOR_BODY = re.compile(r"(?:return\s+\w[\w.()]*|this\.\w+\s*=\s*\w+|return)\s*;")
_GETTER_NAME = re.compile(r"^(get|is|set|with)[A-Z_]\w*$")


def _call_edges(idx: Index) -> dict[str, list[Edge]]:
    """src -> its kept ``calls`` edges (confidence >= CALL_CONFIDENCE_MIN), one per callee, the most confident
    when several call sites reach the same callee."""
    best: dict[str, dict[str, Edge]] = {}
    for edge in idx.edges:
        if edge.kind != "calls" or edge.confidence < CALL_CONFIDENCE_MIN:
            continue
        callees = best.setdefault(edge.src, {})
        if edge.dst not in callees or callees[edge.dst].confidence < edge.confidence:
            callees[edge.dst] = edge
    return {src: list(callees.values()) for src, callees in best.items()}


def _certainty(edge: Edge) -> float:
    """An edge's confidence for path purposes: a call Spring wiring selected counts as certain (1.0)."""
    return 1.0 if edge.kind == "calls" and edge.confidence >= WIRED_CONFIDENCE else edge.confidence


@dataclass
class Reach:
    """How a method is reached from the entry: its shallowest ``depth``, its best-path ``confidence`` (over all
    paths within the depth limit, the highest minimum edge certainty) and the uncertain edges on that best path.
    Wired dispatch counts as certain (see ``_certainty``)."""

    depth: int
    confidence: float = 1.0
    inferred_via: list[Edge] = field(default_factory=list)


def reachable_methods(idx: Index, entry_symbol: str, max_depth: int = MAX_DEPTH) -> dict[str, Reach]:
    """symbol id -> Reach from the entry. Depth is breadth-first; confidence is a bottleneck-path search done
    layer by layer (a label survives only when it beats every shallower label of the same method)."""
    calls = _call_edges(idx)
    depth: dict[str, int] = {entry_symbol: 0}
    frontier = [entry_symbol]
    for d in range(max_depth):
        nxt_frontier = []
        for current in frontier:
            for edge in calls.get(current, []):
                if edge.dst not in depth:
                    depth[edge.dst] = d + 1
                    nxt_frontier.append(edge.dst)
        frontier = nxt_frontier

    # best[v] = (confidence, layer); layers[k][v] = (confidence, edge into v, predecessor's layer)
    best: dict[str, tuple[float, int]] = {entry_symbol: (1.0, 0)}
    layers: list[dict[str, tuple[float, Edge | None, int]]] = [{entry_symbol: (1.0, None, -1)}]
    for k in range(1, max_depth + 1):
        layer: dict[str, tuple[float, Edge | None, int]] = {}
        for u, (conf_u, _, _) in layers[k - 1].items():
            for edge in calls.get(u, []):
                conf = min(conf_u, _certainty(edge))
                if conf <= best.get(edge.dst, (-1.0, 0))[0] or conf <= layer.get(edge.dst, (-1.0,))[0]:
                    continue
                layer[edge.dst] = (conf, edge, k - 1)
        if not layer:
            break
        for v, (conf, _, _) in layer.items():
            best[v] = (conf, k)
        layers.append(layer)

    out: dict[str, Reach] = {}
    for v, (conf, k) in best.items():
        via: list[Edge] = []
        node, layer_k = v, k
        while layer_k > 0:
            _, edge, prev = layers[layer_k][node]
            if _certainty(edge) < 1.0:
                via.append(edge)
            node, layer_k = edge.src, prev
        out[v] = Reach(depth=depth[v], confidence=conf, inferred_via=via[::-1])
    return out


def _windows(lines: list[tuple[int, int]], max_line: int) -> list[tuple[int, int]]:
    return [(max(1, a), min(max_line, b)) for a, b in lines]


class _SourceCache:
    """Per-build file cache so ordering passes and rendering share reads."""

    def __init__(self, root: Path):
        self.root = root
        self._cache: dict[str, list[str]] = {}

    def lines(self, file: str) -> list[str]:
        if file not in self._cache:
            self._cache[file] = textio.read_lines(self.root / file)
        return self._cache[file]

    def total(self, file: str) -> int:
        return len(self.lines(file))


def _is_trivial_accessor(sym: Symbol, src: _SourceCache) -> bool:
    """True for methods whose body is a single return/assignment (getters, setters, one-line delegates),
    whether the body spans lines or shares one line with the signature."""
    if sym.kind not in ("method", "constructor"):
        return False
    raw = "\n".join(src.lines(sym.file)[sym.start - 1 : sym.end])
    open_brace = raw.find("{")
    close_brace = raw.rfind("}")
    if open_brace < 0 or close_brace <= open_brace:
        return False
    stmts = [s.strip() for s in raw[open_brace + 1 : close_brace].split(";") if s.strip()]
    if len(stmts) != 1 or not _ACCESSOR_BODY.fullmatch(stmts[0] + ";"):
        return False
    return bool(_GETTER_NAME.match(sym.name)) or sym.end - sym.start <= 3


def _method_source(idx: Index, src: _SourceCache, sym_id: str, full: bool) -> tuple[list[list], list[dict]]:
    """(shown lines as [n, text] pairs, coverage windows)."""
    sym = idx.symbol(sym_id)
    if sym is None:
        return [], []
    lines = src.lines(sym.file)
    total = len(lines)
    if full:
        shown = [[n, lines[n - 1]] for n in range(sym.start, min(sym.end, total) + 1)]
        return shown, [{"file": sym.file, "start": sym.start, "end": min(sym.end, total)}]
    unit = idx.units.get(sym_id, {})
    keep: set[int] = set()
    windows: list[tuple[int, int]] = []
    for c in unit.get("controls", []) + unit.get("returns", []):
        if c.get("line"):
            for n in range(c["line"] - TRIM_PAD, c["line"] + TRIM_PAD + 1):
                keep.add(n)
            windows.append((max(sym.start, c["line"] - TRIM_PAD), min(sym.end, c["line"] + TRIM_PAD)))
    shown = [[n, lines[n - 1]] for n in sorted(keep) if sym.start <= n <= min(sym.end, total)]
    return shown, [{"file": sym.file, "start": a, "end": b} for a, b in _windows(windows, total)]


def _const_lookup(idx: Index) -> dict[str, list[Symbol]]:
    """Every spelling of a constant/field name -> symbols (covers Class.CONST and FQN spellings)."""
    out: dict[str, list[Symbol]] = {}
    for s in idx.symbols:
        if s.kind in ("constant", "field"):
            for name in s.names:
                out.setdefault(name, []).append(s)
    return out


def _prop_lookup(idx: Index) -> dict[str, Symbol]:
    out: dict[str, Symbol] = {}
    for s in idx.symbols:
        if s.kind == "property":
            for name in s.names:
                out[name] = s
    return out


def _grounding(
    idx: Index,
    src: _SourceCache,
    methods: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict]]:
    """(constants, messages, coverage windows): constant/enum declarations and message-property texts the
    shown code references, so a drafter can see and cite their values."""
    consts = _const_lookup(idx)
    props = _prop_lookup(idx)
    found_consts: dict[str, Symbol] = {}
    found_props: dict[str, Symbol] = {}
    for m in methods:
        if not m.get("lines"):
            continue
        text = "\n".join(t for _, t in m["lines"])
        owner = m["names"][-1].split("#")[0] if m.get("names") else ""
        for cls, field_name in _CONST_REF.findall(text):
            for s in consts.get(f"{cls}.{field_name}", []):
                found_consts.setdefault(s.id, s)

        if owner:
            for token in set(_BARE_CONST.findall(text)):
                for s in consts.get(f"{owner}.{token}", []):
                    found_consts.setdefault(s.id, s)
        for lit in m.get("literals", []):
            if isinstance(lit, str) and len(lit) >= 2 and lit.startswith('"') and lit.endswith('"'):
                key = lit[1:-1]
                prop = props.get(key) or props.get(f"prop:{key}")
                if prop is not None:
                    found_props.setdefault(prop.id, prop)

    def _entry(s: Symbol) -> dict[str, Any]:
        lines = src.lines(s.file)
        total = len(lines)
        shown = [[n, lines[n - 1]] for n in range(s.start, min(s.end, total) + 1)]
        entry = {
            "id": s.id,
            "name": s.names[0] if s.names else s.name,
            "file": s.file,
            "start": s.start,
            "end": s.end,
            "lines": shown,
        }
        if isinstance(s.attrs.get("value"), str):
            entry["value"] = s.attrs["value"]
        return entry

    constants = [_entry(s) for s in sorted(found_consts.values(), key=lambda s: s.id)]
    messages = [_entry(s) for s in sorted(found_props.values(), key=lambda s: s.id)]
    windows = [{"file": s.file, "start": s.start, "end": s.end} for s in found_consts.values()]
    windows += [{"file": s.file, "start": s.start, "end": s.end} for s in found_props.values()]
    return constants, messages, windows


def _package_purpose(ws: Workspace, module: str | None, fp: str | None) -> str | None:
    """The package purpose a drafter must respect: architecture map first, then an existing stored doc."""
    if not module or not fp:
        return None
    from derive_spec.store import _arch_purpose

    purpose = _arch_purpose(ws, module, fp)
    if purpose:
        return purpose
    doc = load_doc(ws, module, fp)
    for pkg in doc.get("packages", []):
        if pkg.get("purpose"):
            return pkg["purpose"]
    return None


def _edge_ref(edge: Edge, candidates: int) -> dict[str, Any]:
    return {
        "src": edge.src,
        "dst": edge.dst,
        "file": edge.file,
        "line": edge.line,
        "confidence": edge.confidence,
        "candidates": candidates,
        "reason": edge.reason,
    }


_UNKNOWN_ORDER = {"omitted_edge": 0, "stubbed_method": 1, "depth_limit": 2}


def _unknowns(idx: Index, methods: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """What the bundle does not show, as ``{kind, at, ...}`` records (``at`` is the bundle method concerned):

    - ``omitted_edge``: a call edge below CALL_CONFIDENCE_MIN at a call site where no candidate was kept
      (unwired dispatch to three or more candidates, or only conditional candidates). Sites where wiring kept
      one candidate are resolved, so their demoted candidates are not unknowns.
    - ``stubbed_method``: a method shown as a signature stub (reason ``budget``) or as trimmed control lines
      (reason ``trimmed``).
    - ``depth_limit``: a method at MAX_DEPTH whose kept call edges reach methods the bundle does not show
      (callees already shown through a shallower route hide nothing).
    """
    shown = {m["id"]: m for m in methods}

    def _label(sym_id: str) -> str:
        sym = shown.get(sym_id) or idx.symbol(sym_id)
        if sym is None:
            return sym_id
        names = sym["names"] if isinstance(sym, dict) else sym.names
        return names[-1] if names else (sym["name"] if isinstance(sym, dict) else sym.name)

    sites: dict[tuple[str, int | None], list[Edge]] = {}
    for edge in idx.edges:
        if edge.kind == "calls" and edge.src in shown:
            sites.setdefault((edge.src, edge.line), []).append(edge)

    out: list[dict[str, Any]] = []
    kept_callees: dict[str, set[str]] = {}
    for (src_id, line), edges in sites.items():
        kept = {e.dst for e in edges if e.confidence >= CALL_CONFIDENCE_MIN}
        if kept:
            kept_callees.setdefault(src_id, set()).update(kept)
            continue
        for e in edges:
            out.append(
                {
                    "kind": "omitted_edge",
                    "at": src_id,
                    "name": _label(src_id),
                    "depth": shown[src_id]["depth"],
                    "file": e.file or shown[src_id]["file"],
                    "line": line,
                    "target": e.dst,
                    "target_name": _label(e.dst),
                    "candidates": len(edges),
                    "confidence": e.confidence,
                    "reason": e.reason,
                }
            )
    for m in methods:
        where = {
            "at": m["id"],
            "name": _label(m["id"]),
            "depth": m["depth"],
            "file": m["file"],
            "start": m["start"],
            "end": m["end"],
        }
        if not m.get("lines"):
            out.append({"kind": "stubbed_method", **where, "reason": "budget"})
        elif m.get("trimmed"):
            out.append({"kind": "stubbed_method", **where, "reason": "trimmed"})
        hidden = kept_callees.get(m["id"], set()) - shown.keys()
        if m["depth"] >= MAX_DEPTH and hidden:
            out.append({"kind": "depth_limit", **where, "reason": "depth limit", "callees": len(hidden)})
    out.sort(
        key=lambda u: (
            _UNKNOWN_ORDER[u["kind"]],
            u["depth"],
            u["at"],
            u.get("line") or 0,
            u.get("target", ""),
        )
    )
    return out


def build(
    idx: Index,
    ws: Workspace,
    source_root: Path,
    entry_id: str,
    assignment: dict[str, dict[str, Any]],
    ledger: Ledger,
    config: ProjectConfig,
    budget: int | None = None,
) -> dict[str, Any]:
    budget = budget or config.char_budget
    entry = next((e for e in idx.entrypoints if e.id == entry_id), None)
    if entry is None:
        raise KeyError(f"unknown entry point {entry_id!r} (see `derive-spec graph`, entrypoint list)")
    entry_sym = idx.symbol(entry.symbol)
    owner = assignment.get(entry_id) or (assignment.get(entry_sym.parent) if entry_sym else None) or {}

    reach = reachable_methods(idx, entry.symbol)
    site_size: dict[tuple[str, int | None], int] = {}
    for e in idx.edges:
        if e.kind == "calls":
            site_size[(e.src, e.line)] = site_size.get((e.src, e.line), 0) + 1
    methods = {sid: r.depth for sid, r in reach.items()}

    src = _SourceCache(source_root)
    java_methods = {sid: d for sid, d in methods.items() if (s := idx.symbol(sid)) and s.lang == "java"}
    ordered = sorted(
        java_methods.items(),
        key=lambda item: (
            item[1] + (ACCESSOR_PENALTY if _is_trivial_accessor(idx.symbol(item[0]), src) else 0),
            item[0],
        ),
    )

    out_methods: list[dict[str, Any]] = []
    coverage: list[dict[str, int | str]] = []
    used = 0
    for sym_id, depth in ordered:
        sym = idx.symbol(sym_id)
        if used < budget:
            shown, windows = _method_source(idx, src, sym_id, full=True)
            chars = sum(len(t) for _, t in shown)
            if used + chars > budget:
                shown, windows = _method_source(idx, src, sym_id, full=False)
                chars = sum(len(t) for _, t in shown)
        else:
            shown, chars, windows = [], 0, []
        used += chars
        unit = idx.units.get(sym_id, {})
        trimmed = not (windows and windows[0]["start"] == sym.start and windows[0]["end"] == sym.end)
        rec: dict[str, Any] = {
            "id": sym_id,
            "file": sym.file,
            "name": sym.name,
            "depth": depth,
            "start": sym.start,
            "end": sym.end,
            "names": sym.names,
            "path_confidence": reach[sym_id].confidence,
        }
        if reach[sym_id].inferred_via:
            rec["inferred_via"] = [
                _edge_ref(e, site_size[(e.src, e.line)]) for e in reach[sym_id].inferred_via
            ]
        if sym.attrs.get("signature"):
            rec["signature"] = sym.attrs["signature"]
        if shown:  # only methods with source carry the bulky fields
            rec["lines"] = shown
            rec["trimmed"] = trimmed
            annotations = [a["code"] for a in sym.attrs.get("annotations", [])]
            if annotations:
                rec["annotations"] = annotations
            literals = [lit["code"] for lit in unit.get("literals", [])][:30]
            if literals:
                rec["literals"] = literals
            if unit.get("flows"):
                rec["flows"] = unit["flows"][:20]
        out_methods.append(rec)
        coverage.extend(windows)

    def _linked(item: Any) -> Any:
        from derive_spec.index import Edge as _Edge

        if isinstance(item, _Edge):
            return {
                "kind": item.kind,
                "src": item.src,
                "dst": item.dst,
                "file": item.file,
                "line": item.line,
                "reason": item.reason,
            }
        if isinstance(item, str):
            return item
        return {"id": item.id, "file": item.file, "start": item.start, "end": item.end, "attrs": item.attrs}

    linked = {
        "views": [idx.symbol(e.dst) for e in idx.edges if e.kind == "renders_view" and e.src == entry.symbol],
        "procedures": [
            e.dst
            for e in idx.edges
            if e.kind == "invokes_procedure" and e.src in {m["id"] for m in out_methods}
        ],
        "properties": [
            e.dst for e in idx.edges if e.kind == "reads_property" and e.src in {m["id"] for m in out_methods}
        ],
        "ajax_in": [e for e in idx.edges if e.kind in {"ajax_calls", "posts_to"} and e.dst == entry.symbol],
        "secures": [e for e in idx.edges if e.kind == "secures" and e.dst == entry.symbol],
        "batch": [e.src for e in idx.edges if e.kind == "runs_step" and e.dst == entry.symbol],
        "tables": [
            e for e in idx.edges if e.kind == "touches_table" and e.src in {m["id"] for m in out_methods}
        ],
    }

    constants, messages, grounding_windows = _grounding(idx, src, out_methods)
    for w in grounding_windows:
        if w not in coverage:
            coverage.append(w)

    bundle_methods = {m["id"] for m in out_methods}
    from derive_spec.config import judge_counts_for

    judge_counts = judge_counts_for(ws.root)
    existing = []
    for ent in ledger.entries.values():
        if ent.get("status") not in (
            "verified",
            "judged",
            "accepted",
        ):  # judged ones too, or revisers go blind
            continue
        doc = load_doc(ws, ent["module"], ent["feature_package"])
        for st in doc["statements"]:
            if st["id"] != ent["id"]:
                continue
            for ev in st["evidence"]:
                resolved = idx.resolve(ev["file"], ev["symbol"])
                if any(r.id in bundle_methods for r in resolved):
                    existing.append(
                        {
                            "id": st["id"],
                            "title": st["title"],
                            "requirement": st["requirement"],
                            "gaps": st.get("gaps", []),
                            "module": ent["module"],
                            "feature_package": ent["feature_package"],
                            "evidence": [
                                {
                                    "file": ev["file"],
                                    "start_line": ev["start_line"],
                                    "end_line": ev["end_line"],
                                    "symbol": ev["symbol"],
                                }
                                for ev in st["evidence"]
                            ],
                            # so a reviser can carry them over: a revision replaces both with its own
                            "priority": priority_of(ent, judge_counts)["value"],
                            **({"rule_card": rule_card_of(ent)} if rule_card_of(ent) else {}),
                        }
                    )
                    break

    unknowns = _unknowns(idx, out_methods)

    bundle = {
        "version": BUNDLE_VERSION,
        "cpg_id": idx.cpg_id,
        "entry": {"id": entry_id, "kind": entry.kind, "symbol": entry.symbol, **entry.attrs},
        "assignment": owner,
        "module": owner.get("module"),
        "feature_package": owner.get("feature_package"),
        "package_purpose": _package_purpose(ws, owner.get("module"), owner.get("feature_package")),
        "methods": out_methods,
        "linked": {k: [_linked(x) for x in v if x] for k, v in linked.items()},
        "grounding": {"constants": constants, "messages": messages},
        "existing_statements": existing,
        "expansions": [],
        "unknowns": unknowns,
        "coverage": coverage,
        "chars": used,
        "budget": budget,
    }
    bundle["bundle_id"] = hashlib.sha256(
        json.dumps(bundle, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()[:16]
    return bundle


def save_bundle(ws: Workspace, bundle: dict[str, Any]) -> None:
    path = ws.bundles_dir / f"{bundle['bundle_id']}.json"
    atomic_write_json(path, bundle)
    ledger = Ledger.load(ws)
    known = ledger.entries.get(bundle["bundle_id"])
    if not known:
        ledger.entries[bundle["bundle_id"]] = {
            "bundle_id": bundle["bundle_id"],
            "entry": bundle["entry"]["id"],
            "cpg_id": bundle["cpg_id"],
            "attempts": 0,
            "status": "issued",
            "created": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        ledger.save(ws)


def expand(
    idx: Index,
    ws: Workspace,
    source_root: Path,
    bundle_id: str,
    *,
    symbol: str | None = None,
    file: str | None = None,
    start: int | None = None,
    end: int | None = None,
    config: ProjectConfig,
) -> dict[str, Any]:
    """Add a method or a window to the bundle: coverage plus the actual source, under ``expansions``
    (count-capped by ``expand_budget``)."""
    path = ws.bundles_dir / f"{bundle_id}.json"
    bundle = read_json(path, None)
    if bundle is None:
        raise KeyError(f"unknown bundle {bundle_id!r}")
    ledger = Ledger.load(ws)
    entry_rec = ledger.entries.get(bundle["bundle_id"], {})
    expands = entry_rec.get("expands", 0)
    if expands >= config.expand_budget:
        raise ValueError(f"expand budget exhausted ({config.expand_budget})")
    if symbol:
        exact = [s for s in idx.symbols if s.id == symbol]
        candidates = exact or [s for s in idx.symbols if symbol in s.names]
        if not candidates:
            raise KeyError(f"no symbol {symbol!r}")
        spans = {(s.file, s.start, s.end) for s in candidates}
        if len(spans) > 1:
            # Overloads (constructors especially) share a name: picking the first silently burned budget on
            # the wrong body. Refuse before spending budget and list ids the drafter can pass instead.
            listing = "; ".join(f"{s.id} ({s.file}:{s.start}-{s.end})" for s in candidates[:10])
            raise ValueError(
                f"{symbol!r} matches {len(candidates)} symbols — pass one symbol id or --file/--start/--end "
                f"(no budget spent): {listing}"
            )
        sym = candidates[0]
        window = {"file": sym.file, "start": sym.start, "end": sym.end}
    elif file and start and end:
        window = {"file": str(file), "start": start, "end": end}
    else:
        raise ValueError("expand needs --symbol or --file/--start/--end")
    if window not in bundle["coverage"]:
        bundle["coverage"].append(window)
    if "unknowns" in bundle:  # an expanded stub is shown in full now; it is no longer an unknown
        bundle["unknowns"] = [
            u
            for u in bundle["unknowns"]
            if not (
                u["kind"] == "stubbed_method"
                and u["file"] == window["file"]
                and window["start"] <= u["start"]
                and u["end"] <= window["end"]
            )
        ]
    lines = textio.read_lines(source_root / window["file"])
    hi = min(window["end"], len(lines))
    shown = [[n, lines[n - 1]] for n in range(window["start"], hi + 1)]
    expansions = bundle.setdefault("expansions", [])
    if not any(
        e["file"] == window["file"] and e["start"] == window["start"] and e["end"] == window["end"]
        for e in expansions
    ):
        expansions.append({**window, "lines": shown, **({"symbol": symbol} if symbol else {})})
    entry_rec["expands"] = expands + 1
    ledger.entries[bundle["bundle_id"]] = entry_rec
    ledger.save(ws)
    atomic_write_json(path, bundle)
    return bundle


def coverage_contains(bundle: dict[str, Any], file: str, start: int, end: int) -> bool:
    return any(
        w["file"] == file and w["start"] <= start and end <= w["end"] for w in bundle.get("coverage", [])
    )


UNKNOWNS_LISTED = 10  # per group; omitted edges count call sites
OMITTED_NAMES_LISTED = 5  # candidate names per omitted call site

_UNKNOWN_GROUPS = (
    (
        "omitted_edge",
        None,
        f"omitted call edges (dispatch candidates below confidence {CALL_CONFIDENCE_MIN:g})",
    ),
    ("stubbed_method", "budget", "stubbed (budget ran out — signature only)"),
    ("stubbed_method", "trimmed", "trimmed (control lines only)"),
    ("depth_limit", None, f"depth limit (calls past d{MAX_DEPTH} not followed)"),
)


def _render_unknowns(bundle: dict[str, Any]) -> list[str]:
    """The ``## unknowns`` section: what the bundle does not show, grouped with complete counts and the first
    UNKNOWNS_LISTED items per group (for omitted edges, the first UNKNOWNS_LISTED call sites, one line each). A bundle without the key predates unknown tracking: not measured."""
    if "unknowns" not in bundle:
        return [
            "## unknowns — not measured",
            "this bundle predates unknown tracking, so it may leave out calls and code without saying so; "
            f"rebuild it with `derive-spec context build {bundle['entry']['id']}`",
        ]
    unknowns = bundle["unknowns"]
    out = [f"## unknowns ({len(unknowns)}) — what this bundle does not show; do not claim absence past these"]
    if not unknowns:
        out.append("none found")
        return out
    for kind, reason, title in _UNKNOWN_GROUPS:
        items = [u for u in unknowns if u["kind"] == kind and (reason is None or u.get("reason") == reason)]
        if not items:
            continue
        if kind == "omitted_edge":  # one line per call site: a 16-way dispatch must not crowd out the others
            sites: dict[tuple, list[dict[str, Any]]] = {}
            for u in items:
                sites.setdefault((u["at"], u["file"], u["line"]), []).append(u)
            out.append(f"### {title}: {len(items)} at {len(sites)} call sites")
            for group in list(sites.values())[:UNKNOWNS_LISTED]:
                u = group[0]
                names = [g.get("target_name", g["target"]) for g in group]
                shown = ", ".join(names[:OMITTED_NAMES_LISTED])
                if len(names) > OMITTED_NAMES_LISTED:
                    shown += f", … {len(names) - OMITTED_NAMES_LISTED} more"
                confs = sorted({g["confidence"] for g in group})
                conf = f"{confs[0]:g}" if len(confs) == 1 else f"{confs[0]:g}–{confs[-1]:g}"
                out.append(
                    f"- d{u['depth']} {u.get('name', u['at'])} — {u['file']}:{u['line']} → "
                    f"{len(group)} candidates: {shown} (confidence {conf})"
                )
            if len(sites) > UNKNOWNS_LISTED:
                out.append(
                    f"  … {len(sites) - UNKNOWNS_LISTED} more call sites (see `unknowns` in the bundle JSON)"
                )
            continue
        out.append(f"### {title}: {len(items)}")
        for u in items[:UNKNOWNS_LISTED]:
            at = u.get("name", u["at"])
            if kind == "depth_limit":
                out.append(
                    f"- d{u['depth']} {at} — {u['file']}:{u['start']}-{u['end']} ({u['callees']} callees)"
                )
            else:
                out.append(f"- d{u['depth']} {at} — {u['file']}:{u['start']}-{u['end']}")
        if len(items) > UNKNOWNS_LISTED:
            out.append(f"  … {len(items) - UNKNOWNS_LISTED} more (see `unknowns` in the bundle JSON)")
    return out


def render_text(
    bundle: dict[str, Any], stub_depth: int = STUB_DEPTH_DEFAULT, code_depth: int | None = None
) -> str:
    """Compact text form of a bundle for a shell-only drafter: numbered code per method, linked facts,
    grounding values, and signature-only stubs summarized beyond ``stub_depth``.

    ``code_depth`` pages big bundles: methods deeper than it render as stub lines even when the JSON
    carries their code, keeping one rendering under a shell output limit; drill down by raising it or
    with `context expand`.
    """
    out: list[str] = []
    entry = bundle["entry"]
    out.append(f"# bundle {bundle['bundle_id']} — entry {entry['id']} ({entry['kind']})")
    assignment = f"{bundle.get('module')}/{bundle.get('feature_package')}"
    out.append(f"assignment: {assignment}")
    if bundle.get("package_purpose"):
        out.append(f"purpose: {bundle['package_purpose']}  (fixed — do not send package_purpose)")
    out.append(f"budget: {bundle['chars']}/{bundle['budget']} chars")

    existing = bundle.get("existing_statements", [])
    out.append("")
    out.append(
        f"## existing statements ({len(existing)}) — each needs a decision: keep | retire | revise:<id>"
    )
    for st in existing:
        evs = ", ".join(f"{ev['file']}:{ev['start_line']}-{ev['end_line']}" for ev in st["evidence"])
        tag = f" [{st['priority']}]" if st.get("priority") else ""  # older bundles carry no priority
        out.append(f'- {st["id"]}{tag} "{st["title"]}" [{st["module"]}/{st["feature_package"]}] {evs}')
        if st.get("requirement"):  # bundles issued before the text was carried have titles only
            out.append(f"    {st['requirement']}")
        for gap in st.get("gaps", []):  # a revision must carry these (or resolve them) — never drop silently
            out.append(f"    gap: {gap}")
        defect = (st.get("rule_card") or {}).get("suspected_defect")
        if defect:
            out.append(f"    suspected defect: {defect}")
        if st.get("rule_card"):
            out.append(f"    rule card: {', '.join(k for k in st['rule_card'])} (see the bundle JSON)")

    linked = bundle.get("linked", {})
    out.append("")
    out.append("## linked")
    for key in ("views", "procedures", "properties", "ajax_in", "secures", "batch", "tables"):
        items = linked.get(key) or []
        if not items:
            continue
        parts = []
        for it in items:
            if isinstance(it, str):
                parts.append(it)
            elif it.get("kind"):  # edge: kind + destination (+ why), file/line only when dst nameless
                where = it["dst"] if not it["dst"].startswith("url:") else (it.get("file") or it["dst"])
                reason = f" — {it['reason']}" if it.get("reason") else ""
                parts.append(f"{where}{reason}".rstrip())
            else:
                parts.append(f"{it['id']} ({it['file']}:{it['start']}-{it['end']})")
        out.append(f"{key}: " + "; ".join(parts))

    grounding = bundle.get("grounding", {})
    constants = grounding.get("constants", [])
    messages = grounding.get("messages", [])
    if constants or messages:
        out.append("")
        out.append("## grounding (cite the declaration line when you use a value)")
        for c in constants:
            value = f" = {c['value']}" if "value" in c else ""
            out.append(f"- constant {c['name']}{value} — {c['file']}:{c['start']}-{c['end']}")
        for msg in messages:
            value = f" = {msg['value']}" if "value" in msg else ""
            out.append(f"- message {msg['name']}{value} — {msg['file']}:{msg['start']}-{msg['end']}")

    out.append("")
    out.append("## methods")
    stubs: dict[int, list[str]] = {}
    deep_count = 0
    for m in bundle.get("methods", []):
        label = m["names"][-1] if m.get("names") else m["name"]
        where = f"{m['file']}:{m['start']}-{m['end']}"
        if not m.get("lines") or (code_depth is not None and m["depth"] > code_depth):
            stub = f"  d{m['depth']} {label} — {where} — {m.get('signature', '')}".rstrip(" —")
            if m.get("lines"):
                stub += " [code available: raise --depth]"
            if m["depth"] <= stub_depth:
                stubs.setdefault(m["depth"], []).append(stub)
            else:
                deep_count += 1
            continue
        state = "trimmed" if m.get("trimmed") else "full"
        out.append(f"### d{m['depth']} {label} — {where} [{state}]")
        if m.get("annotations"):
            out.append("annotations: " + "; ".join(m["annotations"]))
        for n, text in m["lines"]:
            out.append(f"{n:>5}  {text}")
        if m.get("literals"):
            out.append("literals: " + ", ".join(m["literals"]))
        out.append("")
    if stubs or deep_count:
        out.append(
            "## stubs (signature only — run `derive-spec context expand <bundle> --symbol <Class#method>` to see and cite)"
        )
        for depth in sorted(stubs):
            out.extend(stubs[depth])
        if deep_count:
            out.append(
                f"  … {deep_count} methods deeper than d{stub_depth} omitted (use --stub-depth {MAX_DEPTH} to list)"
            )

    out.append("")
    out.extend(_render_unknowns(bundle))

    expansions = bundle.get("expansions", [])
    if expansions:
        out.append("")
        out.append(f"## expansions ({len(expansions)})")
        for e in expansions:
            label = f" ({e['symbol']})" if e.get("symbol") else ""
            out.append(f"### {e['file']}:{e['start']}-{e['end']}{label}")
            for n, text in e["lines"]:
                out.append(f"{n:>5}  {text}")
    return "\n".join(out)
