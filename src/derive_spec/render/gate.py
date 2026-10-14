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


def run(root: Path, mode: str = "changes", name: str | None = None) -> tuple[bool, dict[str, Any]]:
    exe = shutil.which("openspec")
    if exe is None:
        raise FileNotFoundError("openspec not on PATH (npm install -g @fission-ai/openspec)")
    cmd = [exe, "validate"]
    if name:
        cmd.append(name)
        cmd.append("--type", "change" if mode == "changes" else "spec")
    else:
        cmd.append("--changes" if mode == "changes" else "--specs")
    cmd += ["--strict", "--json"]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=root, timeout=120)
    report = json.loads(proc.stdout) if proc.stdout.strip() else {}
    ok = proc.returncode == 0
    return ok, report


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
