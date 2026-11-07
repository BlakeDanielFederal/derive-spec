# Spec Delta

## ADDED Requirements

### Requirement: Answers recorded after propose can be drafted in
`ds2 propose <run> --only <slug> --redraft` SHALL remove that group's change directory and its recorded change state and draft the change again from the current dispositions, replaying unchanged runner calls from the journal; it SHALL refuse with exit 2, changing nothing, without `--only`, and with `E_HANDOFF_FROZEN` for a handed-off run.

#### Scenario: A late answer reaches the draft
- **WHEN** a gate-passed change's rule RULE-003 gets a `skip` answer after propose, and `ds2 propose <run> --only payroll-guards --redraft` runs
- **THEN** the re-drafted change's proposal names RULE-003 out of scope, the run's other change directories keep their sha256, and calls whose prompts did not change replay from the journal

#### Scenario: A frozen run is not redrafted
- **WHEN** `ds2 propose <run> --only payroll-guards --redraft` runs over a handed-off run
- **THEN** it exits 2 with `E_HANDOFF_FROZEN` and every change file keeps its sha256

## MODIFIED Requirements

### Requirement: Item selection and labels are deterministic
The packet build SHALL derive every item's why-needs-a-person labels from recorded state
and SHALL invent no calls: a non-empty `suspectedDefect` → "possible legacy bug: keep or
fix"; confidence below High → "confirm as described" with the rule's SME question; a P0
rule in `coverage.p0Unjudged` → "the P0 panel did not judge this rule"; answers or
judgments carried from a prior run → "carried from run <run-id>". Clean High-confidence
rules carrying nothing SHALL enter only through their group's bulk question
("keep them all?" / "not-sure all"), never individually.

#### Scenario: Clean rules appear only in the bulk question
- **WHEN** a group's five rules are all High-confidence with no defects, SME questions, or unjudged P0s, and none carries anything from a prior run
- **THEN** the packet lists none of them individually and shows one bulk question naming all five ids

#### Scenario: A rule carries two labels
- **WHEN** a P0 rule has both a suspected defect and an unjudged panel flag
- **THEN** its packet item lists both labels

#### Scenario: A carried clean rule is listed on its own
- **WHEN** a clean High-confidence rule matches a prior run's answered rule
- **THEN** it is listed individually with the label "carried from run <run-id>" and left out of its group's bulk question

### Requirement: Dispositions are optional steering
The pipeline SHALL run keep-by-default when no store exists. `propose` SHALL warn
`W_PACKET_OPEN` for each group whose rules needing a call — flagged by a label or carrying
answers or judgments from a prior run — lack recorded dispositions; a warning that never
blocks. Ids in the store that the run's catalog no longer has SHALL be reported as stale by
`packet status`.

#### Scenario: No packet, no block
- **WHEN** `ds2 run` executes end to end with no dispositions store present
- **THEN** every stage completes and the report carries `W_PACKET_OPEN` warnings for groups with flagged rules

#### Scenario: A stale id is visible
- **WHEN** the store holds an entry for RULE-099 but the run's catalog ends at RULE-035
- **THEN** `packet status` reports RULE-099 as stale and no join counts it

#### Scenario: An unconfirmed carry stays open
- **WHEN** a group's only call is a clean rule carrying a prior run's answer that has not been ingested
- **THEN** `propose` warns `W_PACKET_OPEN` for that group and `packet status` counts one call needed and none decided

### Requirement: The tracker gains disposition columns
The tracker SHALL join each run's dispositions store onto items through the same
citation join as the other rungs, SHALL record the disposition on the item's extensible
keys under the run-qualified rule id, and SHALL add per-feature `callsNeeded` (rules
needing a call: flagged, or carrying from a prior run) and `decided` (those with a recorded
disposition) to the rollups.

#### Scenario: A decided defect shows in the feature rollup
- **WHEN** a feature's item carries a rule with a suspected defect whose disposition was recorded `keep`
- **THEN** the feature's rollup counts one call needed and one decided, and the item's record carries the disposition

#### Scenario: A carried call is counted
- **WHEN** a feature's item is cited by a clean rule of run B that carries an answer from run A, not yet ingested
- **THEN** the feature's rollup counts one call needed and none decided
