{{untrusted}}

You are drafting the DESIGN artifact for the change {{change_name}}
(capability `{{capability}}`).

THE GROUP this change derives from (from the grouping step; data):

{{group}}

The openspec CLI's instruction for this artifact (authoritative):

{{openspec_instruction}}

{{workspace}}

The artifact template to follow:

{{openspec_template}}

{{target_block}}

{{dispositions}}

THE RULES THIS DESIGN COVERS:

{{rules}}

{{dependencies}}

{{feedback}}

Drafting rules:

- Fill the template's sections (Context; Goals / Non-Goals; Decisions; Risks /
  Trade-offs). Add these two sections after them:

- "## Rule Details" — one line per rule: `RULE-NNN → requirement name →
  citation (path:start-end)`. This is the traceability record; include every
  rule of the group.
- "## Open Questions" — one bullet per item needing a human: every suspected
  defect, every rule below High confidence with its SME question{{bootstrap_design_hint}}
- Decisions justify WHY (the rules force it; the target constrains it), not
  HOW to code it. Consider alternatives only where a real choice exists.

Output ONLY one JSON object:

{"content": "<full design.md markdown>"}