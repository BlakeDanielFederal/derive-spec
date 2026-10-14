"""Review-facing reports alongside the rendered specs: gaps, unassigned code, proposals."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from derive_spec.workspace import Workspace, atomic_write_text


def write_gaps(ws: Workspace, module: str, fp: str, gaps: list[dict[str, Any]]) -> Path:
    path = ws.reports_dir / "gaps" / module / f"{fp}.md"
    lines = [f"# Gaps: {module}/{fp}", ""]
    if not gaps:
        lines.append("No open questions.")
    for g in gaps:
        lines.append(f"- **{g['statement']}** ({g['id']}): {g['gap']}")
    atomic_write_text(path, "\n".join(lines) + "\n")
    return path


def write_unassigned(ws: Workspace, entries: list[dict[str, Any]]) -> Path:
    path = ws.reports_dir / "unassigned.md"
    lines = ["# Unassigned code", ""]
    if not entries:
        lines.append("Everything has a module and feature package.")
    for e in entries:
        lines.append(f"- `{e['symbol']}` ({e['file']}:{e['line']}): {e.get('reason', 'no fitting module')}")
    atomic_write_text(path, "\n".join(lines) + "\n")
    return path


def write_proposals(ws: Workspace, proposals: list[dict[str, Any]]) -> Path:
    path = ws.reports_dir / "proposals.md"
    lines = ["# Proposed feature packages", "Awaiting approval in the architecture map.", ""]
    for p in proposals:
        lines.append(f"- `{p['module']}/{p['feature_package']}` — {p['purpose']}")
        if p.get("rationale"):
            lines.append(f"  - rationale: {p['rationale']}")
        covering = ", ".join(p.get("covers", []))
        lines.append(f"  - covers: {covering}")
    atomic_write_text(path, "\n".join(lines) + "\n")
    return path
