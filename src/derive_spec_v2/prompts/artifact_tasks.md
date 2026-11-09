{{untrusted}}

You are drafting the TASKS artifact for the change {{change_name}}
(capability `{{capability}}`). Tasks are the implementation steps a
developer runs through; every task states how to verify itself.

THE GROUP this change derives from (from the grouping step; data):

{{group}}

The openspec CLI's instruction for this artifact (authoritative):

{{openspec_instruction}}

{{workspace}}

The artifact template to follow:

{{openspec_template}}

THE REQUIREMENTS THESE TASKS IMPLEMENT (from the delta spec):

{{rules}}

{{dependencies}}

{{target_tasks}}

{{feedback}}

Drafting rules:

- Numbered task groups: `## 1. <Group>` with checkbox items `- [ ] 1.1 ...`.
- Group tasks by requirement; the requirement's scenarios are the verification
  targets.
- Every task ends with its verification, inline: "... and verify with <test or
  check that proves the WHEN/THEN scenario>".
- No trailing "testing" group — verification lives inside each task.
- Tasks reference requirements by name or RULE-NNN id, never file paths of
  the legacy system.

Output ONLY one JSON object:

{"content": "<full tasks.md markdown>"}