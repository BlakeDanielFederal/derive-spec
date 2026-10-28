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


def trace_record(rule: RuleCard, capability: str, artifact: str) -> dict[str, str]:
    """The traceability sidecar entry: rule → requirement → citation."""
    return {
        "ruleId": rule.ruleId or "",
        "name": rule.name,
        "requirement": rule.name,  # requirement is named after the rule
        "citation": rule.source,
        "capability": capability,
        "artifact": artifact,
    }
