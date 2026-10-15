"""Phase 9 — hand-off of verified derived requirements to the target repo.

The extraction pipeline (context → submit → render) proves the legacy behavior and files it as OpenSpec
requirements. Nothing yet tells the *target* repo what to do with them. This module closes that loop:

- :func:`plan` packs verified/judged statements into an agent-facing packet (requirement, scenarios,
  legacy evidence) so the host agent can compare each one with the target code.
- :func:`record` ingests the agent's per-statement labels (``added`` / ``modified`` / ``satisfied``,
  each grounded in target code it must cite) onto the ledger. Codes are findings, never exceptions —
  a bad label in a batch must not lose the good ones.
- :func:`tasks` turns the labeled verdicts into the OpenSpec change's ``tasks.md`` (one task per
  scenario needing work; satisfied statements collapse into an "Already satisfied" section). It is a
  pure function: it never writes into ``openspec/`` — writing is the caller's concern.
- :func:`report` aggregates label coverage so the agent knows when every statement has a verdict.

The CLI resolves the target root via ``derive_spec.config.resolve_target``; these functions take the
resolved :class:`~pathlib.Path` so the module stays reusable outside a configured workspace.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from derive_spec.findings import Finding, error, warn
from derive_spec.store import Ledger, load_doc
from derive_spec.workspace import Workspace, read_json

VERDICTS = ("added", "modified", "satisfied")
PLAN_STATUSES = {"verified", "judged"}
# Where a target repo states its per-task verification command (openspec's own conventions).
_CONVENTION_FILES = ("AGENTS.md", "openspec/AGENTS.md", "openspec/project.md")
_VERIFY_CMD_RE = re.compile(r"(?P<cmd>(?:\./)?(?:mvn|gradlew|gradle)\s+[^\n`)>]*\btest\b[^\n`)>]*)", re.I)
_DEFAULT_VERIFY_CMD = "mvn clean test"


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def statement_docs(
    ws: Workspace, module: str | None = None, fp: str | None = None
) -> list[tuple[str, str, list[dict[str, Any]]]]:
    """(module, feature_package, statements) for every package with statements in the store,
    optionally narrowed to one module (or one module/feature package)."""
    out: list[tuple[str, str, list[dict[str, Any]]]] = []
    root = ws.statements_dir
    if not root.is_dir():
        return out
    for mod_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        if module and mod_dir.name != module:
            continue
        for fp_file in sorted(mod_dir.glob("*.json")):
            if fp and fp_file.stem != fp:
                continue
            doc = read_json(fp_file, None)
            if doc and doc.get("statements"):
                out.append((mod_dir.name, fp_file.stem, doc["statements"]))
    return out


# ---------------------------------------------------------------- plan


def plan(ws: Workspace, module: str | None = None, fp: str | None = None) -> dict[str, Any]:
    """The agent-facing packet: one entry per verified/judged statement, sorted by id."""
    docs = statement_docs(ws, module, fp)
    ledger = Ledger.load(ws)
    items = []
    for mod, feat, statements in docs:
        for st in statements:
            entry = ledger.entries.get(st["id"])
            if entry and entry.get("status") not in PLAN_STATUSES:
                continue  # retired/stale statements are not hand-off material
            items.append(
                {
                    "id": st["id"],
                    "module": mod,
                    "feature_package": feat,
                    "title": st["title"],
                    "requirement": st["requirement"],
                    "scenarios": st["scenarios"],
                    "evidence": [
                        {k: ev[k] for k in ("file", "start_line", "end_line", "symbol")}
                        for ev in st["evidence"]
                    ],
                    "legacy_citations": [_citation(ev) for ev in st["evidence"]],
                }
            )
    items.sort(key=lambda i: i["id"])
    return {
        "module": module,
        "feature_package": fp,
        "count": len(items),
        "statements": items,
    }


def _citation(ev: dict[str, Any]) -> str:
    symbol = f" [{ev['symbol']}]" if ev.get("symbol") else ""
    return f"{ev['file']}:{ev['start_line']}-{ev['end_line']}{symbol}"


# ---------------------------------------------------------------- record


def record(ws: Workspace, labels: list[dict[str, Any]], target_root: Path) -> dict[str, Any]:
    """Ingest verdict labels onto the ledger entries. Errors are findings, so one bad label does not
    lose the good ones in the same batch. Re-recording an id overwrites its verdict."""
    findings: list[Finding] = []
    recorded: list[dict[str, str]] = []
    recorded_ids: set[str] = set()
    with ws.lock():
        ledger = Ledger.load(ws)
        for label in labels:
            if not isinstance(label, dict) or not isinstance(label.get("id"), str) or not label["id"]:
                findings.append(error("E_HANDOFF_LABEL", "each label needs an object with an 'id' string"))
                continue
            sid = label["id"]
            if sid in recorded_ids:
                findings.append(
                    warn("W_HANDOFF_DUP_LABEL", "label given twice; the later one wins", element=sid)
                )
            if sid not in ledger.entries:
                findings.append(error("E_HANDOFF_UNKNOWN_ID", "no ledger entry for this id", element=sid))
                continue
            entry = ledger.entries[sid]
            if entry.get("status") not in PLAN_STATUSES:
                findings.append(
                    error("E_HANDOFF_NOT_OPEN", f"statement status is {entry.get('status')}", element=sid)
                )
                continue
            verdict = label.get("verdict")
            if verdict not in VERDICTS:
                findings.append(
                    error("E_HANDOFF_VERDICT", f"verdict must be one of {', '.join(VERDICTS)}", element=sid)
                )
                continue
            raw_evidence = label.get("target_evidence")
            if raw_evidence is None and verdict != "added":
                findings.append(
                    error(
                        "E_HANDOFF_EVIDENCE_REQUIRED",
                        f"'{verdict}' labels must cite target evidence",
                        element=sid,
                    )
                )
                continue
            target_evidence, ev_findings = _validate_target_evidence(raw_evidence, target_root, sid)
            findings.extend(ev_findings)
            if ev_findings:
                continue
            note = label.get("note", "")
            if not isinstance(note, str):
                findings.append(error("E_HANDOFF_LABEL", "'note' must be a string", element=sid))
                continue
            at = _now()
            entry["handoff"] = {
                "verdict": verdict,
                "target_evidence": target_evidence,
                "note": note,
                "at": at,
            }
            entry["updated"] = at
            entry["history"].append(
                {"at": at, "status": entry["status"], "by": "handoff", "verdict": verdict}
            )
            ledger.entries[sid] = entry
            ledger.save(ws)
            recorded.append({"id": sid, "verdict": verdict, "at": at})
            recorded_ids.add(sid)
    return {"recorded": recorded, "findings": [f.to_dict() for f in findings]}


def _validate_target_evidence(
    raw: Any, target_root: Path, sid: str
) -> tuple[list[dict[str, Any]], list[Finding]]:
    """Shape + file-existence check; returns the normalized entries and any findings."""
    findings: list[Finding] = []
    if raw is None:
        return [], findings
    if not isinstance(raw, list) or not raw:
        findings.append(
            error("E_HANDOFF_EVIDENCE_SHAPE", "'target_evidence' must be a non-empty list", element=sid)
        )
        return [], findings
    ok: list[dict[str, Any]] = []
    for i, ev in enumerate(raw):
        if not isinstance(ev, dict):
            findings.append(
                error(
                    "E_HANDOFF_EVIDENCE_SHAPE",
                    "each evidence item must be an object",
                    element=sid,
                    pointer=f"$[{i}]",
                )
            )
            continue
        start, end = ev.get("start_line"), ev.get("end_line")
        file, symbol = ev.get("file"), ev.get("symbol")
        shape_ok = (
            isinstance(file, str)
            and bool(file)
            and isinstance(start, int)
            and not isinstance(start, bool)
            and start >= 1
            and isinstance(end, int)
            and not isinstance(end, bool)
            and end >= 1
            and start <= end
            and isinstance(symbol, str)
            and bool(symbol)
        )
        if not shape_ok:
            findings.append(
                error(
                    "E_HANDOFF_EVIDENCE_SHAPE",
                    "evidence needs file, symbol and start_line <= end_line (ints >= 1)",
                    element=sid,
                    pointer=f"$[{i}]",
                )
            )
            continue
        if not (target_root / Path(file)).is_file():
            findings.append(
                error(
                    "E_HANDOFF_EVIDENCE_FILE",
                    f"no such file under the target root: {file}",
                    element=sid,
                    path=file,
                    line=start,
                    pointer=f"$[{i}]",
                )
            )
            continue
        ok.append({"file": file, "start_line": start, "end_line": end, "symbol": symbol})
    return ok, findings


# ---------------------------------------------------------------- tasks


def tasks(ws: Workspace, module: str, fp: str, target_root: Path) -> dict[str, Any]:
    """Render ``tasks.md`` content from statements **filtered by handoff verdict**.

    ``added``/``modified`` statements produce one implementation task per scenario; ``satisfied``
    statements land in a collapsible "Already satisfied" section; statements without a verdict are
    skipped (record them first). Returns the suggested openspec path and the content — nothing is
    written.
    """
    statements = sorted(load_doc(ws, module, fp).get("statements", []), key=lambda s: s["id"])
    ledger = Ledger.load(ws)
    tasked: list[str] = []
    satisfied: list[str] = []
    skipped: list[str] = []
    task_lines: list[str] = []
    satisfied_lines: list[str] = []

    verify_cmd = _verify_command(target_root)
    for st in statements:
        entry = ledger.entries.get(st["id"]) or {}
        verdict = (entry.get("handoff") or {}).get("verdict")
        if verdict == "satisfied":
            satisfied.append(st["id"])
            for ev in entry["handoff"].get("target_evidence") or []:
                satisfied_lines.append(f"- {st['id']} {st['title']} — satisfied: {_citation(ev)}")
            continue
        if verdict not in VERDICTS:
            skipped.append(st["id"])
            continue
        tasked.append(st["id"])
        for i, sc in enumerate(st["scenarios"], start=1):
            suffix = f" ({st['id']})" if i == 1 else f" ({st['id']}.{i})"
            task_lines.append(f"- [ ] Implement {st['title']}: {sc['name']}{suffix}")
            task_lines.append(f"  - WHEN {sc['when']}")
            task_lines.append(f"  - THEN {sc['then']}")

    lines = [f"# Tasks: derive-{module}-{fp}", ""]
    lines += task_lines
    if satisfied:
        lines += [
            "",
            f"<details><summary>Already satisfied ({len(satisfied)})</summary>",
            "",
            *satisfied_lines,
            "",
            "</details>",
            "",
        ]
    lines += [
        "",
        f"- [ ] Verify: `{verify_cmd}` passes; keep the Modulith structure test (`ApplicationModules.verify()`) green.",
        "",
    ]
    return {
        "path_suggestion": f"openspec/changes/derive-{module}-{fp}/tasks.md",
        "content": "\n".join(lines),
        "counts": {
            "statements": len(statements),
            "tasks": sum(len(st["scenarios"]) for st in statements if st["id"] in tasked),
            "satisfied": len(satisfied),
            "skipped": len(skipped),
        },
        "ids": {"tasked": tasked, "satisfied": satisfied, "skipped": skipped},
    }


def _verify_command(target_root: Path) -> str:
    """The target repo's own per-task verification command, if ``AGENTS.md``/``openspec/project.md``
    states one; otherwise the default ``mvn clean test``."""
    for name in _CONVENTION_FILES:
        path = target_root / name
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        m = _VERIFY_CMD_RE.search(text)
        if m:
            return " ".join(m.group("cmd").split())
    return _DEFAULT_VERIFY_CMD


# ---------------------------------------------------------------- report


def report(ws: Workspace, module: str | None = None) -> dict[str, Any]:
    """Hand-off coverage per package: counts by verdict plus the statements without a label."""
    ledger = Ledger.load(ws)
    packages = []
    totals = {"statements": 0, "verdicts": {v: 0 for v in VERDICTS}, "unlabeled": []}
    for mod, feat, statements in statement_docs(ws, module):
        verdicts = {v: 0 for v in VERDICTS}
        unlabeled = []
        for st in sorted(statements, key=lambda s: s["id"]):
            verdict = (ledger.entries.get(st["id"]) or {}).get("handoff", {}).get("verdict")
            if verdict in verdicts:
                verdicts[verdict] += 1
            else:
                unlabeled.append(st["id"])
        packages.append(
            {
                "module": mod,
                "feature_package": feat,
                "statements": len(statements),
                "verdicts": verdicts,
                "unlabeled": unlabeled,
            }
        )
        totals["statements"] += len(statements)
        for v in VERDICTS:
            totals["verdicts"][v] += verdicts[v]
        totals["unlabeled"].extend(unlabeled)
    return {"packages": packages, "totals": totals}
