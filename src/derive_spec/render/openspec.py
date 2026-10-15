"""Deterministic SpecStatements → OpenSpec rendering.

Two layouts:
- **change** (default): one change per feature package, ``derive-<module>-<fp>``, with an ADDED delta —
  this lands inside tsca-api's delta-first OpenSpec workflow so humans can apply it requirement by
  requirement.
- **baseline**: main specs at ``openspec/specs/<module>/<fp>/spec.md``.

Output is sorted by statement id, so re-rendering produces minimal diffs.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from derive_spec.workspace import Workspace, atomic_write_text

PROPOSAL_WHY = (
    "Behavior extracted from the legacy application for {key}. Statements below were drafted from "
    "analysis-produced context and machine-verified against the source; each requirement's evidence "
    "(file, lines, anchors) is recorded in traceability/{module}/{fp}.json. Review before applying."
)


def requirement_block(st: dict[str, Any], pending: list[tuple[int | None, str]] | None = None) -> str:
    """`pending`: (decision number, question) pairs from the proposal plan that may change this
    requirement — a numbered decision of the proposal, or (None, question) for a deferred question
    flagged spec_affecting — rendered as a note so the spec (verified legacy behavior) never reads as
    contradicting the open question."""
    lines = [f"### Requirement: {st['title']}", "", st["requirement"], ""]
    for n, question in pending or []:
        if n is None:
            lines += [
                f"> Open question: “{question}” (design.md, Open Questions). This requirement records "
                "the verified legacy behavior; the answer may adjust it.",
                "",
            ]
        else:
            lines += [
                f"> Pending decision {n}: “{question}” (proposal.md, Decisions Needed). This requirement "
                "records the verified legacy behavior; the decision may change it.",
                "",
            ]
    for sc in st["scenarios"]:
        lines += [
            f"#### Scenario: {sc['name']}",
            "",
            f"- **WHEN** {sc['when']}",
            f"- **THEN** {sc['then']}",
            "",
        ]
    return "\n".join(lines).rstrip() + "\n"


def spec_doc(
    purpose: str,
    statements: list[dict[str, Any]],
    *,
    header: str,
    req_section: str,
    ordered: bool = False,
    pending: dict[str, list[tuple[int | None, str]]] | None = None,
) -> str:
    pend = pending or {}
    blocks = (
        [requirement_block(s, pend.get(s["id"])) + "\n" for s in statements]
        if ordered
        else sort_blocks(statements)
    )
    body = "".join(blocks).rstrip() + "\n"
    return f"{header}\n\n## Purpose\n{purpose}\n\n## {req_section}\n\n{body}"


def sort_blocks(statements: list[dict[str, Any]]) -> list[str]:
    return [requirement_block(s) + "\n" for s in sorted(statements, key=lambda s: s["id"])]


def change_name(module: str, fp: str) -> str:
    return f"derive-{module}-{fp}"


def render_change(
    root: Path,
    module: str,
    fp: str,
    purpose: str,
    statements: list[dict[str, Any]],
    gaps: list[dict[str, Any]],
    plan: dict[str, Any] | None = None,
    facts: dict[str, Any] | None = None,
) -> list[Path]:
    """Without a proposal plan: a requirements-only change (the proposal check fails it). With one: the full
    package — proposal.md, design.md, tasks.md from the plan, and the spec delta ordered by theme."""
    base = root / "openspec" / "changes" / change_name(module, fp)
    if plan is not None:
        from derive_spec.proposal import render_package, statements_by_theme

        written = render_package(base, plan, statements, facts or {}, change_name(module, fp))
        pending: dict[str, list[tuple[int | None, str]]] = {}
        for n, decision in enumerate(plan["decisions"], start=1):
            for sid in decision["statement_ids"]:
                pending.setdefault(sid, []).append((n, decision["question"]))
        for question in plan.get("deferred_questions", []):
            if question.get("spec_affecting"):
                for sid in question["statement_ids"]:
                    pending.setdefault(sid, []).append((None, question["question"]))
        specs_dir = base / "specs" / module / fp
        atomic_write_text(
            specs_dir / "spec.md",
            spec_doc(
                purpose,
                statements_by_theme(plan, statements),
                header=f"# {fp} (delta)",
                req_section="ADDED Requirements",
                ordered=True,
                pending=pending,
            ),
        )
        return [*written, specs_dir / "spec.md"]
    key = f"{module}/{fp}"
    why = PROPOSAL_WHY.format(key=key, module=module, fp=fp)
    if len(why) < 50:
        why += "." * (50 - len(why))
    written: list[Path] = []

    adds = "\n".join(f"- ADDED: {s['title']}" for s in sorted(statements, key=lambda s: s["id"]))
    gap_note = (
        f"\n\nThe derivation surfaced {len(gaps)} open question(s); see reports/gaps/{module}/{fp}.md."
        if gaps
        else ""
    )
    atomic_write_text(
        base / "proposal.md",
        f"# Proposal: {change_name(module, fp)}\n\n## Why\n{why}\n\n## What Changes\n{adds}\n{gap_note}\n\n"
        f"## Impact\n- Affected specs: {key}\n",
    )
    written.append(base / "proposal.md")

    tasks = "# Tasks\n\n- [ ] Domain review of every derived requirement\n- [ ] Resolve the gap list (reports/gaps/{m}/{f}.md)\n- [ ] Implement in the target module\n"
    atomic_write_text(base / "tasks.md", tasks.format(m=module, f=fp))
    written.append(base / "tasks.md")

    specs_dir = base / "specs" / module / fp
    atomic_write_text(
        specs_dir / "spec.md",
        spec_doc(purpose, statements, header=f"# {fp} (delta)", req_section="ADDED Requirements"),
    )
    written.append(specs_dir / "spec.md")
    return written


def render_baseline(
    ws: Workspace, module: str, fp: str, purpose: str, statements: list[dict[str, Any]]
) -> Path:
    path = ws.specs_dir / module / fp / "spec.md"
    atomic_write_text(path, spec_doc(purpose, statements, header=f"# {fp}", req_section="Requirements"))
    return path
