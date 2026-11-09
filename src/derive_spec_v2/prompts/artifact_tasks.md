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
- One task group per rule key (or per requirement when one requirement covers
  several keys), in the spec's order, named with the key: `## 2. <behavior>
  (RULE-017)`.
- Tests come before code. Each group's tasks run in this order:
  1. write the tests for the key's scenarios — the rows in
     `tests/test-plan.md` name them — and run them: they must fail (red);
  2. implement the behavior in the target stack;
  3. run those tests again, record each row `green` with the exact command
     that passed, and run the parity harness for this change
     (`python .derive-spec/parity/harness.py openspec/changes/<change-id>`).
- Every task ends with its verification, inline: "... and verify with <test or
  check that proves the WHEN/THEN scenario>".
- No trailing "testing" group — verification lives inside each task.
- Tasks reference requirements by name or RULE-NNN id, never file paths of
  the legacy system.

Output ONLY one JSON object:

{"content": "<full tasks.md markdown>"}