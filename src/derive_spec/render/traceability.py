"""Traceability sidecars: every rendered requirement maps back to the verified evidence.

Kept outside ``openspec/`` (OpenSpec's format has no place for evidence). One file per feature package,
``traceability/<module>/<fp>.json``, recording the source repo/commit, per-statement evidence with the
hash of the cited range text, the Joern locators from ``analysis_ref``, and the statement's computed basis
from the ledger (``unmeasured`` when the ledger has none), and its priority and rule card (unrated and empty
when the ledger has none).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from derive_spec import textio
from derive_spec.store import Ledger, basis_of, panel_of, priority_of, referee_of, rule_card_of
from derive_spec.workspace import Workspace, atomic_write_json


def _evidence_record(ev: dict[str, Any], source_root: Path) -> dict[str, Any]:
    path = source_root / ev["file"]
    record: dict[str, Any] = {
        "file": ev["file"],
        "start_line": ev["start_line"],
        "end_line": ev["end_line"],
        "symbol": ev["symbol"],
        "anchors": ev["anchors"],
    }
    if path.exists():
        lines = textio.read_lines(path)
        record["range_sha256"] = textio.sha256_text(
            textio.line_range_text(lines, ev["start_line"], ev["end_line"])
        )
        record["file_sha256"] = textio.sha256_file(path)
    if ev.get("analysis_ref"):
        record["analysis_ref"] = ev["analysis_ref"]
    return record


def build(
    ws: Workspace,
    module: str,
    fp: str,
    doc: dict[str, Any],
    source_root: Path,
    source_commit: str | None = None,
    ledger: Ledger | None = None,
) -> dict[str, Any]:
    from derive_spec.config import judge_counts_for

    entries = ledger.entries if ledger else {}
    judge_counts = judge_counts_for(ws.root)
    return {
        "module": module,
        "feature_package": fp,
        "source_root": str(source_root),
        "source_commit": source_commit,
        "requirements": [
            {
                "id": st["id"],
                "title": st["title"],
                "kind": st["kind"],
                "evidence": [_evidence_record(ev, source_root) for ev in st["evidence"]],
                "gaps": st.get("gaps", []),
                "basis": basis_of(entries.get(st["id"], {})),
                "priority": priority_of(entries.get(st["id"], {}), judge_counts),
                "rule_card": rule_card_of(entries.get(st["id"], {})),
                "referee": referee_of(entries.get(st["id"], {}), st),
                "p0_panel": panel_of(entries.get(st["id"], {}), st),
            }
            for st in sorted(doc["statements"], key=lambda s: s["id"])
        ],
    }


def write(ws: Workspace, module: str, fp: str, record: dict[str, Any]) -> Path:
    path = ws.traceability_dir / module / f"{fp}.json"
    atomic_write_json(path, record)
    return path
