# Spec Delta

## ADDED Requirements

### Requirement: Repair reasons are journaled
Every journaled result SHALL carry `repairs`: one entry per reply that failed validation, with the attempt number and the schema errors (field path and message) that reply produced. A result reached on the first attempt SHALL carry an empty list.

#### Scenario: One repair, one reason
- **WHEN** a call's first reply fails with `rules/3/source: source must be one 'path:start-end' citation` and the second validates
- **THEN** the result record's `repairs` is `[{"attempt": 1, "errors": ["rules/3/source: …"]}]` and `attempts` is 2

#### Scenario: Older records read as before
- **WHEN** a journal written before this field is replayed
- **THEN** every result replays and reports no repairs

### Requirement: Repairs are counted in the report
`ds2 status` and PIPELINE_REPORT.md SHALL show how many calls needed a repair and the most frequent schema errors, read from the journal's `repairs` entries.

#### Scenario: The report names the costly validator
- **WHEN** four of six lens calls were repaired and all four reasons name `source`
- **THEN** the report's extraction section lists 4 repaired calls and `source` as the top reason
