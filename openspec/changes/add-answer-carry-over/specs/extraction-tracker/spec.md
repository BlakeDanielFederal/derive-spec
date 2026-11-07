# Spec Delta

## MODIFIED Requirements

### Requirement: Rungs are joined, never recorded
Rungs SHALL be computed by joins on every build — never re-recorded by hand, never persisted between builds — and each item record SHALL carry the covering rule ids per rung, each qualified by the run it comes from as `<run-dir>:<key>`, plus an extensible key set for later columns keyed the same way, so that two runs' equal rule ids never merge.

#### Scenario: A file climbs the ladder across runs
- **WHEN** a file is mined by a first run and a later run confirms a rule citing it that lands in a gate-passed change
- **THEN** its rung is `proposed` and its record names the covering rule id qualified by the later run's directory

#### Scenario: Two runs' RULE-001 stay apart
- **WHEN** runs `run-a` and `run-b` of one estate each confirm a different rule with id RULE-001 citing the same file, and only run-a's has a disposition
- **THEN** the item's record lists `run-a:RULE-001` and `run-b:RULE-001` separately, and only `run-a:RULE-001` carries the disposition
