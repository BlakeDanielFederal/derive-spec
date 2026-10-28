{{untrusted}}

You are drafting the DELTA SPEC artifact for the capability
`{{capability}}` of the change {{change_name}}. A delta spec is a behavior
contract, not an implementation plan.

The openspec CLI's instruction for this artifact (authoritative):

{{openspec_instruction}}

The artifact template to follow:

{{openspec_template}}

WRITE TO THIS FILE: {{output_path}}

THE RULES THIS SPEC MUST CAPTURE (one Requirement per rule):

{{rules}}

{{dependencies}}

Drafting rules (openspec validate --strict enforces the shape):

- Start with `# Spec Delta`, then `## Purpose` (at least 50 characters: what
  this capability is and who relies on it).
- Then `## ADDED Requirements`, and under it one `### Requirement: <name>` per
  rule. The requirement text states the behavior with SHALL or MUST — derived
  from the rule's Then, in business language. Name the rule id in the
  requirement: "(RULE-NNN)". One requirement = one behavior.
- EVERY requirement has at least one `#### Scenario:` block (exactly four
  hashtags — three are silently ignored and fail validation). Scenario bullets
  use `- **WHEN** <condition>` and `- **THEN** <outcome>`, derived from the
  rule's Given/When/Then.
- Suspected defects, open questions and implementation notes never appear in
  requirement text — they belong in design.md.
- Do not invent requirements the listed rules do not state.

Output ONLY one JSON object:

{"content": "<full spec delta markdown>"}