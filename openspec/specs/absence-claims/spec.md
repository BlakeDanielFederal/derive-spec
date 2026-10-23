# absence-claims Specification

## Purpose
Negative requirements claim that something never happens, which a partial bundle cannot prove, so they are declared and checked against the bundle's unknowns.

## Requirements

### Requirement: Drafts may declare an absence claim
A draft statement SHALL accept an optional boolean `absence`, and a statement that says some behavior never occurs SHALL set it to true.

#### Scenario: Declared absence
- **WHEN** a draft sets `absence: true` on a requirement that a notification is never sent
- **THEN** the draft passes schema validation

#### Scenario: Omitted flag
- **WHEN** a draft omits `absence`
- **THEN** it is treated as false

### Requirement: Absence over open unknowns is warned
`derive-spec submit` SHALL warn with `W_ABSENCE_UNPROVEN` when a statement declares `absence: true` and the bundle lists any unknown reachable from the cited methods, naming the unknowns.

#### Scenario: Unknown dispatch on the path
- **WHEN** an absence statement cites a method that calls an interface with two omitted candidates
- **THEN** the finding names both candidates

#### Scenario: Unknown above the cited method
- **WHEN** the only unknown is an omitted edge in a caller of the cited method
- **THEN** submit emits no absence warning

#### Scenario: Fully shown path
- **WHEN** no unknown is reachable from the cited methods
- **THEN** submit emits no absence warning

### Requirement: Undeclared negative wording is warned
Submit SHALL warn with `W_ABSENCE_UNDECLARED` when a requirement contains "SHALL NOT" or "MUST NOT" and `absence` is not true.

#### Scenario: Prohibition without the flag
- **WHEN** a requirement reads "The system SHALL NOT resend a confirmed notice" and `absence` is unset
- **THEN** submit warns and tells the drafter to set `absence` or reword

#### Scenario: Prohibition with the flag
- **WHEN** the same requirement sets `absence: true`
- **THEN** no `W_ABSENCE_UNDECLARED` is emitted

### Requirement: Absence warnings are advisory
Both absence findings SHALL be warnings that do not reject a draft, and SHALL be returned in the submit result and its `--json` output, including on `--dry-run`.

#### Scenario: Real submit
- **WHEN** a draft produces `W_ABSENCE_UNPROVEN`
- **THEN** submit stores the statement and returns the warning

#### Scenario: Dry run
- **WHEN** the same draft is sent with `--dry-run`
- **THEN** the warning is returned and nothing is stored

### Requirement: Unproven absence is recorded as a gap
The draft skill SHALL instruct the drafter to restate an unproven absence as a gap phrased as a decision, with the unknown named, rather than as a requirement.

#### Scenario: Skill guidance
- **WHEN** the installed draft skill is read
- **THEN** it contains the rule and an example of an absence rewritten as a gap
