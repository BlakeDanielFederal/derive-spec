"""The final gate: ``openspec validate --strict`` on the rendered output.

Issues are mapped back to statement ids through the requirement index in the issue path
(``requirements[i]``), so the drafting loop can find the statement that failed.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


def run(root: Path, mode: str = "change", names: list[str] | None = None) -> tuple[bool, dict[str, Any]]:
    """Validate with ``openspec validate --strict --json``.

    ``mode`` is the render mode ("change"/"changes" or "baseline"/"specs"). With ``names`` only those
    changes or specs are validated, so unrelated items in the repo cannot fail (or pass) the gate. The
    gate never passes vacuously: zero validated items is a failure.
    """
    exe = shutil.which("openspec")
    if exe is None:
        raise FileNotFoundError("openspec not on PATH (npm install -g @fission-ai/openspec)")
    kind = "change" if mode in ("change", "changes") else "spec"
    commands = (
        [[exe, "validate", name, "--type", kind] for name in names]
        if names
        else [[exe, "validate", "--changes" if kind == "change" else "--specs"]]
    )
    items: list[dict[str, Any]] = []
    errors: list[str] = []
    ok = True
    for cmd in commands:
        proc = subprocess.run(
            [*cmd, "--strict", "--json"], capture_output=True, text=True, cwd=root, timeout=120
        )
        try:
            report = json.loads(proc.stdout) if proc.stdout.strip() else {}
        except json.JSONDecodeError:
            report = {}
            errors.append((proc.stdout + proc.stderr).strip()[-500:])
        items.extend(report.get("items", []))
        ok = ok and proc.returncode == 0
    passed = sum(1 for it in items if it.get("valid"))
    summary = {"items": len(items), "passed": passed, "failed": len(items) - passed}
    if not items:
        ok = False
        errors.append("openspec validated nothing; the gate does not pass vacuously")
    result: dict[str, Any] = {"items": items, "summary": {"totals": summary}}
    if errors:
        result["errors"] = errors
    return ok, result


def map_issues_to_statements(
    report: dict[str, Any], statements: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    mapped = []
    by_title = {s["title"]: s["id"] for s in statements}
    for item in report.get("items", []):
        for issue in item.get("issues", []):
            record = {
                "level": issue.get("level"),
                "message": issue.get("message"),
                "line": issue.get("line"),
                "change": item.get("id"),
            }
            title = issue.get("message", "")
            for t, sid in by_title.items():
                if t in title:
                    record["statement"] = sid
                    break
            mapped.append(record)
    return mapped
