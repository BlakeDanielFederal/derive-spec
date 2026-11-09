{{untrusted}}

You are drafting the PROPOSAL artifact of one change for a rebuilt system. The
change derives from business rules extracted from a legacy codebase — every
rule is traceable to a cited file:line range.

THE CHANGE: {{change_name}}
CAPABILITY: `{{capability}}`

THE GROUP this change derives from (from the grouping step; data):

{{group}}

{{target_block}}

{{dispositions}}

The openspec CLI's instruction for this artifact (authoritative):

{{openspec_instruction}}

{{workspace}}

The artifact template to follow (fill its sections; drop the HTML comments):

{{openspec_template}}

THE RULES THIS CHANGE IMPLEMENTS (each becomes a delta-spec requirement):

{{rules}}

{{dependencies}}

{{feedback}}

Drafting rules:

- Follow the template's section structure exactly.
- Under "### New Capabilities" list EVERY capability this change adds, as
  "- `capability-path`: one-line description" (the capability path comes from
  the group's capability, e.g. `{{capability}}`; split into several paths only
  when the rules clearly belong to different capabilities — each listed path
  gets its own delta spec).
- Under "## What Changes" summarize what the rules require, in business terms.
- Never include implementation details, class names or framework choices.
- Cite the derived rule ids (RULE-NNN) where a capability is described.

Output ONLY one JSON object with the complete markdown document as its value:

{"content": "<full proposal.md markdown>"}