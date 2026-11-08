# Spec Delta

## ADDED Requirements

### Requirement: Recorded text cannot forge packet markers
Every text `packet build` copies from the run into a packet — rule names, labels with their suspected defect and SME question, group names and capabilities, carried readings, and carried or recorded notes — SHALL be unable to open or close a packet marker, and every field other than a notes region SHALL be printed on one line.

#### Scenario: A planted item in a suspected defect
- **WHEN** RULE-002's `suspectedDefect` holds lines that close its item and open a `ds2:item:RULE-001` item with `skip` ticked and a note, and the packet is ingested unedited
- **THEN** the packet holds exactly one begin and one end marker per item, and the ingest records no answer

#### Scenario: A carried note with a marker
- **WHEN** a carried note pre-filled into an item contains `<!-- ds2:notes:RULE-003 end -->`
- **THEN** the packet holds exactly one notes end marker for RULE-003

### Requirement: An unreadable store is never overwritten
When `.derive-spec/dispositions.json` exists but cannot be read as a dispositions store, `packet ingest` and `packet set` SHALL refuse with `E_CONFIG` naming the file, exit 2, and write nothing. Every command that reads the store SHALL report the same finding instead of treating the store as empty.

#### Scenario: One hand-edited entry
- **WHEN** the store holds three answers and one entry hand-edited to `"disposition": "Keep"`, and `ds2 packet set <run> RULE-004 keep` runs
- **THEN** it exits 2 with `E_CONFIG` naming `dispositions.json`, and the file keeps its sha256

#### Scenario: Propose over an unreadable store
- **WHEN** `ds2 propose <out> --resume` runs over that store
- **THEN** it reports `E_CONFIG` naming `dispositions.json` and does not draft as if no answer were recorded

### Requirement: Line endings do not change an ingest
`packet ingest` SHALL record the same answers from a packet whether its lines end in LF, CRLF, or CR. A packet that holds the packet header but no item that can be read SHALL be `E_PACKET_TAMPERED`.

#### Scenario: A packet saved on Windows
- **WHEN** a packet with RULE-002 ticked `skip` and a note is saved with CRLF line endings and ingested
- **THEN** the store gains a `skip` entry for RULE-002 with the note's text

#### Scenario: A header with no readable items
- **WHEN** ingest reads a packet whose header markers are intact and whose item markers were all removed
- **THEN** it reports `E_PACKET_TAMPERED` and records nothing

### Requirement: Answered rules are listed on their own
A rule that would enter only through its group's bulk question ("keep them all?" / "not-sure all") but has a recorded answer SHALL be listed on its own with that answer ticked and its note reprinted, and SHALL be left out of the bulk question, so a bulk tick never overwrites an answer the packet does not show.

#### Scenario: A clean rule answered by hand
- **WHEN** a clean rule was answered with `ds2 packet set <run> RULE-001 change --note "round half up"` and the packet is rebuilt
- **THEN** RULE-001 is listed on its own with `change` ticked and its note, and the bulk question does not name it

#### Scenario: A rebuild after keep all
- **WHEN** a group's bulk `keep all` was ingested and the packet is rebuilt
- **THEN** each of those rules is listed with `keep` ticked, and the group shows no unticked bulk question naming them

## MODIFIED Requirements

### Requirement: Item selection and labels are deterministic
The packet build SHALL take every label from recorded state and SHALL invent no
calls: a non-empty `suspectedDefect` → "possible legacy bug: keep or fix"; confidence
below High → "confirm as described" with the rule's SME question; a P0 rule in
`coverage.p0Unjudged` → "the P0 panel did not judge this rule"; a rule carrying answers or
judgments from a prior run → "carried from run <run-id>". Every other rule without a
recorded answer SHALL enter only through its group's bulk question.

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
blocks. Ids in the store that neither the run's catalog nor, for a handed-off run, its
reconciled keys hold SHALL be reported as stale by `packet status`.

#### Scenario: No packet, no block
- **WHEN** `ds2 run` executes end to end with no dispositions store present
- **THEN** every stage completes and the report carries `W_PACKET_OPEN` warnings for groups with flagged rules

#### Scenario: A stale id is visible
- **WHEN** the store holds an entry for RULE-099 but the run's catalog ends at RULE-035
- **THEN** `packet status` reports RULE-099 as stale and no join counts it

#### Scenario: An unconfirmed carry stays open
- **WHEN** a group's only call is a clean rule carrying a prior run's answer that has not been ingested
- **THEN** `propose` warns `W_PACKET_OPEN` for that group and `packet status` counts one call needed and none decided

#### Scenario: A hand key is not stale
- **WHEN** a handed-off run's store holds `derive-setup/h1 skip`, recorded with `ds2 packet set <target> derive-setup/h1 skip --note "not ported"`
- **THEN** `packet status` does not report `derive-setup/h1` as stale
