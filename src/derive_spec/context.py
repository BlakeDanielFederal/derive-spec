"""Context bundles: the bounded slice a drafter is allowed to see and cite.

A bundle holds, for one entry point: the assignment, the call tree over the linked index (depth- and
confidence-bounded), per-method numbered source (full when it fits, otherwise control lines ±2 within the
character budget), the security/view/procedure facts linked to the entry, the literal table, data flows,
and an ``existing_statements`` digest (nearby verified statements the drafter must keep/revise/retire).

``coverage`` is what the verifier later enforces: every cited evidence range must lie inside a cited window.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from derive_spec import textio
from derive_spec.config import ProjectConfig
from derive_spec.index import Index
from derive_spec.store import Ledger, load_doc
from derive_spec.workspace import Workspace, atomic_write_json, read_json

CALL_CONFIDENCE_MIN = 0.5
MAX_DEPTH = 6
EXPAND_PAD = 25
TRIM_PAD = 2


def _callee_ids(idx: Index, symbol_id: str) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for edge in idx.edges:
        if edge.src != symbol_id or edge.kind != "calls" or edge.confidence < CALL_CONFIDENCE_MIN:
            continue
        if edge.dst not in seen:
            seen.add(edge.dst)
            out.append(edge.dst)
    return out


def reachable_methods(idx: Index, entry_symbol: str, max_depth: int = MAX_DEPTH) -> dict[str, int]:
    """symbol id -> shallowest call depth from the entry."""
    depth: dict[str, int] = {entry_symbol: 0}
    frontier = [(entry_symbol, 0)]
    while frontier:
        current, d = frontier.pop(0)
        if d >= max_depth:
            continue
        for nxt in _callee_ids(idx, current):
            if nxt not in depth or depth[nxt] > d + 1:
                depth[nxt] = d + 1
                frontier.append((nxt, d + 1))
    return depth


def _windows(lines: list[int], max_line: int) -> list[tuple[int, int]]:
    return [(max(1, a), min(max_line, b)) for a, b in lines]


def _method_source(idx: Index, source_root: Path, sym_id: str, full: bool) -> tuple[list[dict], list[dict]]:
    """(shown lines with numbers, coverage windows)."""
    sym = idx.symbol(sym_id)
    if sym is None:
        return [], []
    file = sym.file
    lines = textio.read_lines(source_root / file)
    total = len(lines)
    if full:
        shown = [{"n": n, "text": lines[n - 1]} for n in range(sym.start, min(sym.end, total) + 1)]
        return shown, [{"file": file, "start": sym.start, "end": min(sym.end, total)}]
    unit = idx.units.get(sym_id, {})
    keep: set[int] = set()
    windows: list[tuple[int, int]] = []
    for c in unit.get("controls", []) + unit.get("returns", []):
        if c.get("line"):
            for n in range(c["line"] - TRIM_PAD, c["line"] + TRIM_PAD + 1):
                keep.add(n)
            windows.append((max(sym.start, c["line"] - TRIM_PAD), min(sym.end, c["line"] + TRIM_PAD)))
    shown = [{"n": n, "text": lines[n - 1]} for n in sorted(keep) if sym.start <= n <= min(sym.end, total)]
    return shown, _windows(windows, total)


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

    methods = reachable_methods(idx, entry.symbol)
    methods.pop(entry.symbol, None)
    methods[entry.symbol] = 0

    out_methods: list[dict[str, Any]] = []
    coverage: list[dict[str, int | str]] = []
    used = 0
    for sym_id, depth in sorted(methods.items(), key=lambda item: (item[1], item[0])):
        sym = idx.symbol(sym_id)
        if sym is None or sym.lang != "java":
            continue
        shown, windows = _method_source(idx, source_root, sym_id, full=used < budget)
        chars = sum(len(x["text"]) for x in shown)
        if used >= budget:
            shown, chars = [], 0  # signature only; out of coverage
            windows = []
        used += chars
        unit = idx.units.get(sym_id, {})
        out_methods.append(
            {
                "id": sym_id,
                "file": sym.file,
                "name": sym.name,
                "depth": depth,
                "start": sym.start,
                "end": sym.end,
                "names": sym.names,
                "signature": sym.attrs.get("signature"),
                "annotations": [a["code"] for a in sym.attrs.get("annotations", [])],
                "lines": shown,
                "trimmed": not (
                    windows and windows[0]["start"] == sym.start and windows[0]["end"] == sym.end
                ),
                "literals": [lit["code"] for lit in unit.get("literals", [])][:30],
                "flows": unit.get("flows", [])[:20],
            }
        )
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
    }

    bundle_methods = {m["id"] for m in out_methods}
    existing = []
    for ent in ledger.entries.values():
        if ent.get("status") != "verified":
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
                        }
                    )
                    break

    bundle = {
        "version": 1,
        "cpg_id": idx.cpg_id,
        "entry": {"id": entry_id, "kind": entry.kind, "symbol": entry.symbol, **entry.attrs},
        "assignment": owner,
        "module": owner.get("module"),
        "feature_package": owner.get("feature_package"),
        "methods": out_methods,
        "linked": {k: [_linked(x) for x in v if x] for k, v in linked.items()},
        "existing_statements": existing,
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
    """Add a method or a window to the bundle's coverage (bounded by ``expand_budget``)."""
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
        candidates = [s for s in idx.symbols if symbol in s.names or s.id == symbol]
        if not candidates:
            raise KeyError(f"no symbol {symbol!r}")
        sym = candidates[0]
        window = {"file": sym.file, "start": sym.start, "end": sym.end}
    elif file and start and end:
        window = {"file": file, "start": start, "end": end}
    else:
        raise ValueError("expand needs --symbol or --file/--start/--end")
    if window not in bundle["coverage"]:
        bundle["coverage"].append(window)
    entry_rec["expands"] = expands + 1
    ledger.entries[bundle["bundle_id"]] = entry_rec
    ledger.save(ws)
    atomic_write_json(path, bundle)
    return bundle


def coverage_contains(bundle: dict[str, Any], file: str, start: int, end: int) -> bool:
    return any(
        w["file"] == file and w["start"] <= start and end <= w["end"] for w in bundle.get("coverage", [])
    )
