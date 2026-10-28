{{untrusted}}

You are grouping business rules into LOGICAL SETS. Each set becomes one change
proposal, so a set must be a coherent business capability: the rules in it
belong together, change together, and can be implemented and reviewed as one
unit.

The rules to group (id, category, priority, name, citation, confidence):

{{rules}}

{{feedback}}

Grouping rules:

- Every rule id must appear in EXACTLY ONE group. No invented ids.
- At least 2 rules per group (a lone rule joins its closest relatives).
- Prefer few, meaningful groups over many small ones; do not exceed the number
  of distinct business capabilities you can name.
- name: human-readable ("Order pricing"); slug: kebab-case ("order-pricing");
  capability: kebab path naming the capability area, e.g. "order-management/pricing"
  or "payroll/taxation"; rationale: one sentence on why these belong together.
- Groups named after business capabilities, never after technical layers.

{{prior}}

Output ONLY one JSON object:

{"groups": [{"name": "...", "slug": "...", "rationale": "...",
"capability": "...", "ruleIds": ["RULE-001", ...]}]}