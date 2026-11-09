"""Rule→artifact mapping: prompt material, gate-issue triage, trace records."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from derive_spec_v2.models.rules import RuleCard
from derive_spec_v2.reconcile import read_requirements
from derive_spec_v2.textio import fence, one_line

# A recorded disposition note is a person's decision: fold it to one line, never cut it short.
_NOTE_LIMIT = 4000


# What a drafting runner returns for every artifact.
class ArtifactContent(BaseModel):
    content: str


def rule_card_block(rule: RuleCard) -> str:
    """A rule card for artifact prompts: everything the drafter needs, fenced
    (rule text is untrusted data)."""
    lines = [
        f"id: {rule.ruleId}",
        f"name: {one_line(rule.name, 120)}",
        f"category: {rule.category} / priority: {rule.priority}",
        f"citation: {rule.source}",
        *([f"anchor: {one_line(rule.anchor, 160)}"] if rule.anchor else []),
        f"requirement (Then): {one_line(rule.then, 400)}",
        f"Given: {one_line(rule.given, 400)}",
        f"When: {one_line(rule.when, 400)}",
    ]
    if rule.parameters:
        lines.append(f"parameters: {one_line(rule.parameters, 400)}")
    if rule.edgeCases:
        lines.append("edge cases: " + "; ".join(one_line(case, 200) for case in rule.edgeCases))
    if rule.suspectedDefect:
        lines.append(f"suspected defect: {one_line(rule.suspectedDefect, 300)}")
    lines.append(f"confidence: {rule.confidence}")
    if rule.smeQuestion:
        lines.append(f"SME question: {one_line(rule.smeQuestion, 300)}")
    return fence("RULE", "\n".join(lines))


def group_block(name: str, rationale: str) -> str:
    """The group a change derives from — text from the grouping reply — one line
    each inside a fence (D4)."""
    lines = [
        f"name: {one_line(name, 200)}",
        f"rationale: {one_line(rationale or '(no rationale recorded)', 600)}",
    ]
    return fence("GROUP", "\n".join(lines))


def workspace_block(instruction: dict[str, Any]) -> str:
    """The workspace config's ``context`` and this artifact's ``rules``, as
    ``openspec instructions`` reports them: operator text, trusted, not fenced (D25)."""
    blocks = []
    context = str(instruction.get("context") or "").strip()
    if context:
        blocks.append("Project context (the workspace's openspec config):\n\n" + context)
    rules = [str(rule).strip() for rule in instruction.get("rules") or [] if str(rule).strip()]
    if rules:
        blocks.append(
            "Artifact rules for this artifact (the workspace's openspec config):\n\n"
            + "\n".join(f"- {rule}" for rule in rules)
        )
    return "\n\n".join(blocks)


def gate_feedback_block(feedback: str) -> str:
    """A gate repair's issues, one line each inside a fence: they can quote the
    previous draft (a requirement name, say), so they are data, not instructions."""
    issues = [one_line(line, 1000) for line in feedback.splitlines() if line.strip()]
    if not issues:
        return ""
    return (
        "The previous draft of this change failed the gate. Fix every issue in the GATE "
        "fence that this artifact can fix:\n" + fence("GATE", "\n".join(f"- {issue}" for issue in issues))
    )


KEY_ISSUE = "[KEY]"  # the tag of a requirement-key issue: always a specs repair


def requirement_key_issues(spec_text: str, path: str, rule_ids: list[str]) -> list[str]:
    """D26: every requirement name ends with keys of this change's rules — the
    shape `reconcile` reads after handoff (one parser for both)."""
    allowed = set(rule_ids)
    issues = []
    for requirement in read_requirements(spec_text, path):
        name = one_line(requirement.name, 200)
        if not requirement.keys:
            issues.append(
                f'{KEY_ISSUE} {path}: requirement "{name}" does not end with its rule keys — end the '
                'name with them in parentheses, as "<name> (RULE-NNN)" or "<name> (RULE-017, RULE-039)"'
            )
            continue
        foreign = [key for key in requirement.keys if key not in allowed]
        if foreign:
            issues.append(
                f'{KEY_ISSUE} {path}: requirement "{name}" ends with {", ".join(foreign)}, which '
                f"this change does not hold — key it only with this change's rules "
                f"({', '.join(rule_ids)})"
            )
    return issues


def issue_to_artifact(issue: str) -> str:
    """Which artifact a gate issue means to re-draft."""
    if issue.startswith(KEY_ISSUE):
        return "specs"  # whatever the quoted requirement name says
    if "listed without a delta spec" in issue:
        return "proposal"  # capability coverage: fix the capability list
    if "proposal.md" in issue:
        return "proposal"
    if "tasks.md" in issue:
        return "tasks"
    if "design.md" in issue:
        return "design"
    return "specs"  # most strict-validate issues are delta-shape issues


def trace_record(rule: RuleCard, capability: str, artifact: str, disposition: str = "") -> dict[str, str]:
    """The traceability sidecar entry: rule → requirement → citation (+ disposition)."""
    return {
        "ruleId": rule.ruleId or "",
        "name": rule.name,
        "requirement": rule.name,  # requirement is named after the rule
        "citation": rule.source,
        "capability": capability,
        "artifact": artifact,
        "disposition": disposition,
    }


def out_of_scope_block(skipped: list[tuple[RuleCard, str]]) -> str:
    """The proposal-draft block for skipped rules (id, name, recorded reason)."""
    if not skipped:
        return ""
    lines = [
        "OUT OF SCOPE (dispositions) — these rules were skipped by a recorded product",
        "decision. List them in the proposal's out-of-scope with their reasons; they get",
        "no requirements:",
    ]
    return _steering(lines, [(rule, "reason", note or "no reason recorded") for rule, note in skipped])


def change_notes_block(changed: list[tuple[RuleCard, str]]) -> str:
    """The design-draft block for intended changes (recorded decisions)."""
    if not changed:
        return ""
    lines = [
        "INTENDED CHANGES (dispositions) — record each of these under Decisions as an",
        "intended change to the legacy behavior. The requirement text stays the rule's",
        "own specification; never rewrite it to match the intended change:",
    ]
    return _steering(lines, [(rule, "intended change", note) for rule, note in changed])


def open_questions_block(not_sure: list[tuple[RuleCard, str]]) -> str:
    """The design-draft block for spec-affecting open questions."""
    if not not_sure:
        return ""
    lines = [
        "SPEC-AFFECTING OPEN QUESTIONS (dispositions) — a person marked these",
        "not-sure. Record each under Open Questions and flag it spec-affecting:",
    ]
    return _steering(lines, [(rule, "question", note) for rule, note in not_sure])


def _steering(header: list[str], items: list[tuple[RuleCard, str, str]]) -> str:
    """A steering block: our header, then the rules' names and notes (text from
    replies and packets) one line each inside a fence (D4)."""
    lines = [
        f"- {rule.ruleId} — {one_line(rule.name, 120)} — {label}: {one_line(note, _NOTE_LIMIT)}"
        for rule, label, note in items
    ]
    return "\n".join(header) + "\n" + fence("DISPOSITIONS", "\n".join(lines))
