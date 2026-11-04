"""Rule→artifact mapping: prompt material, gate-issue triage, trace records."""

from __future__ import annotations

from pydantic import BaseModel

from derive_spec_v2.models.rules import RuleCard
from derive_spec_v2.textio import fence, one_line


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


def issue_to_artifact(issue: str) -> str:
    """Which artifact a gate issue means to re-draft."""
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
    lines += [
        f"- {rule.ruleId} — {rule.name} — reason: {note or 'no reason recorded'}" for rule, note in skipped
    ]
    return "\n".join(lines)


def change_notes_block(changed: list[tuple[RuleCard, str]]) -> str:
    """The design-draft block for intended changes (recorded decisions)."""
    if not changed:
        return ""
    lines = [
        "INTENDED CHANGES (dispositions) — record each of these under Decisions as an",
        "intended change to the legacy behavior. The requirement text stays the rule's",
        "own specification; never rewrite it to match the intended change:",
    ]
    lines += [f"- {rule.ruleId} — {rule.name} — intended change: {note}" for rule, note in changed]
    return "\n".join(lines)


def open_questions_block(not_sure: list[tuple[RuleCard, str]]) -> str:
    """The design-draft block for spec-affecting open questions."""
    if not not_sure:
        return ""
    lines = [
        "SPEC-AFFECTING OPEN QUESTIONS (dispositions) — a person marked these",
        "not-sure. Record each under Open Questions and flag it spec-affecting:",
    ]
    lines += [f"- {rule.ruleId} — {rule.name} — question: {note}" for rule, note in not_sure]
    return "\n".join(lines)
