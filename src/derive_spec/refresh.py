"""``derive-spec refresh``: re-anchor evidence after the code moved.

Each evidence range holds anchors (verbatim code). If the anchors still sit in the cited range, nothing
changes. If they moved (but are unchanged), the new position is found inside the range's enclosing symbol
and the range is updated. If the anchors are gone, the statement is marked ``stale`` for re-drafting.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from derive_spec import textio
from derive_spec.index import Index
from derive_spec.store import Ledger, load_doc
from derive_spec.workspace import Workspace, atomic_write_json


def refresh(ws: Workspace, index: Index, source_root: Path) -> dict[str, Any]:
    ledger = Ledger.load(ws)
    moved: list[dict[str, Any]] = []
    stale: list[str] = []
    for entry in list(ledger.entries.values()):
        if "id" not in entry:
            continue  # bundle records, not statements (statements now also carry a provenance bundle_id)
        doc = load_doc(ws, entry["module"], entry["feature_package"])
        changed = False
        for st in doc["statements"]:
            if st["id"] != entry["id"]:
                continue
            for ev in st["evidence"]:
                file = source_root / ev["file"]
                if not file.exists():
                    entry["status"] = "stale"
                    stale.append(st["id"])
                    break
                lines = textio.read_lines(file)
                anchors = [textio.normalize_ws(a) for a in ev["anchors"]]
                current = textio.normalize_ws(textio.line_range_text(lines, ev["start_line"], ev["end_line"]))
                if all(a in current for a in anchors):
                    continue
                owner = index.innermost(
                    ev["file"], ev["start_line"], ev["end_line"], kinds={"method", "procedure", "function"}
                )
                if owner is None:
                    owner = index.innermost(ev["file"], ev["start_line"], ev["end_line"])
                scope = (owner.start, owner.end) if owner else (1, len(lines))
                body = textio.normalize_ws(textio.line_range_text(lines, scope[0], scope[1]))
                if not all(a in body for a in anchors):
                    entry["status"] = "stale"
                    stale.append(st["id"])
                    break
                # anchors moved inside the same unit: find the tight window around the first anchor
                hit = _find_window(lines, anchors[0], scope)
                if hit:
                    start, _ = hit
                    span = ev["end_line"] - ev["start_line"]
                    ev["start_line"], ev["end_line"] = start, min(start + span, len(lines))
                    moved.append(
                        {"id": st["id"], "file": ev["file"], "to": [ev["start_line"], ev["end_line"]]}
                    )
                    changed = True
        if changed:
            atomic_write_json(ws.statements_file(entry["module"], entry["feature_package"]), doc)
    ledger.save(ws)
    return {"ok": True, "moved": moved, "stale": stale}


def _find_window(lines: list[str], anchor: str, scope: tuple[int, int]) -> tuple[int, int] | None:
    for start in range(scope[0], scope[1] + 1):
        for end in range(start, min(start + 40, scope[1] + 1)):
            if anchor in textio.normalize_ws(textio.line_range_text(lines, start, end)):
                return start, end
    return None
