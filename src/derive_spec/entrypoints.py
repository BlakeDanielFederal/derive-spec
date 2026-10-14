"""Entry-point listing: find what to draft without digging through index.json.

An entry point's assignment is looked up the same way the context bundle does it: the entry id first,
then its symbol, then the symbol's owning class.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from derive_spec.index import EntryPoint, Index


@dataclass(frozen=True)
class EntryFilter:
    kinds: frozenset[str] = frozenset()
    pattern: str | None = None  # case-insensitive regex over id, symbol, file and http paths
    module: str | None = None  # "<module>" or "<module>/<feature-package>"
    unassigned: bool = False


def assignment_for(
    idx: Index, ep: EntryPoint, assignment: dict[str, dict[str, Any]]
) -> dict[str, Any] | None:
    if ep.id in assignment:
        return assignment[ep.id]
    if ep.symbol in assignment:
        return assignment[ep.symbol]
    sym = idx.symbol(ep.symbol)
    if sym is not None and sym.parent and sym.parent in assignment:
        return assignment[sym.parent]
    return None


def row(idx: Index, ep: EntryPoint, assignment: dict[str, dict[str, Any]]) -> dict[str, Any]:
    sym = idx.symbol(ep.symbol)
    placed = assignment_for(idx, ep, assignment)
    out: dict[str, Any] = {
        "id": ep.id,
        "kind": ep.kind,
        "symbol": ep.symbol,
        "file": sym.file if sym else None,
        "line": sym.start if sym else None,
    }
    for key in ("paths", "methods", "roles", "views"):
        if ep.attrs.get(key):
            out[key] = ep.attrs[key]
    out["assignment"] = (
        {k: placed[k] for k in ("module", "feature_package", "status") if k in placed} if placed else None
    )
    return out


def matches(r: dict[str, Any], flt: EntryFilter) -> bool:
    if flt.kinds and r["kind"] not in flt.kinds:
        return False
    placed = r["assignment"]
    if flt.unassigned and placed:
        return False
    if flt.module:
        if not placed:
            return False
        module, _, fp = flt.module.partition("/")
        if placed.get("module") != module or (fp and placed.get("feature_package") != fp):
            return False
    if flt.pattern:
        rx = re.compile(flt.pattern, re.IGNORECASE)
        haystack = [r["id"], r["symbol"], r["file"] or "", *r.get("paths", [])]
        if not any(rx.search(h) for h in haystack):
            return False
    return True


def list_entrypoints(
    idx: Index, assignment: dict[str, dict[str, Any]], flt: EntryFilter
) -> list[dict[str, Any]]:
    rows = [row(idx, ep, assignment) for ep in idx.entrypoints]
    return sorted((r for r in rows if matches(r, flt)), key=lambda r: (r["kind"], r["id"]))
