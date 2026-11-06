# Spec Delta

## MODIFIED Requirements

### Requirement: Prepare generates per-package parity skeletons
`ds2 parity prepare` SHALL write, into every gate-passed change directory that has not been handed off:
`parity/scenarios.json` with one entry per rule of the change (key = ruleId, act
skeleton from the rule's WHEN, `expected` from its THEN, the card's Given and edge
cases as context), plus a `parity/seed.sql` and a `tests/acceptance.md`. A handed-off
change directory SHALL be left untouched and listed as kept. Everything
SHALL be deterministic — zero runner calls.

#### Scenario: A change's scenarios mirror its rules
- **WHEN** `parity prepare` runs over a run whose gate-passed change holds three rules
- **THEN** its `parity/scenarios.json` holds three entries keyed by rule id, each with an act skeleton from its WHEN and an `expected` from its THEN

#### Scenario: A handed-off change is not rewritten
- **WHEN** `parity prepare` runs over a run whose `.derive-spec/handoff.json` lists one of its two gate-passed changes
- **THEN** the listed change's `parity/` and `tests/acceptance.md` keep their sha256, the change is listed as kept, and the other change's files are written

## ADDED Requirements

### Requirement: Parity commands resolve a handed-off target
`ds2 parity status` and `ds2 parity record` given a directory that holds `.derive-spec/run.json` and no run state SHALL act on the run that pointer names. A pointer naming a directory without run state SHALL be an `E_CONFIG` finding, exiting 2.

#### Scenario: Status from the target reports the run
- **WHEN** `ds2 parity status <target> --json` runs in a handed-off target
- **THEN** it prints the same payload as `ds2 parity status <run> --json`

#### Scenario: Record from the target lands in the run
- **WHEN** harness verdicts are piped to `ds2 parity record --stdin <target>`
- **THEN** they are validated and appended to `<run>/.derive-spec/parity.json`, and nothing is written in the target

#### Scenario: A dangling pointer is reported
- **WHEN** the target's `.derive-spec/run.json` names a directory that no longer holds `.derive-spec/state.json`
- **THEN** `ds2 parity status <target>` exits 2 with `E_CONFIG` naming the missing run
