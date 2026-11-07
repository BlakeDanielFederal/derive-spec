# disposition-packets Specification

## Purpose
Asks a person, rule by rule, whether each extracted behavior should exist in the future
system — keep, change, skip, or not sure — through a generated packet whose answers are
recorded as product decisions that the proposal drafts, the trace sidecars, and the
tracker then follow; fully optional, so the pipeline stays autonomous without it.

## Requirements

### Requirement: Packets are generated and marker-driven
`packet build` SHALL generate a markdown packet listing, per rule needing a call, its id,
name, category, priority, citation, and a label naming why it needs a person. The packet
SHALL carry do-not-edit markers around every machine-read part, checkbox lines for
`keep`, `change`, `skip` and `not-sure`, and a notes region per rule whose text is
captured word for word. Rebuilding a packet for the same scope SHALL keep any
already-recorded answers checked and reprint their recorded notes.

#### Scenario: A grouped run gets its calls
- **WHEN** `packet build --group payroll-guards` runs on a run whose group holds one rule with a suspected defect and one Medium-confidence rule with an SME question
- **THEN** the packet lists both rules with their labels and checkboxes, and no others individually

#### Scenario: Rebuild keeps answered items
- **WHEN** a packet is rebuilt after one rule's `keep` answer was ingested
- **THEN** that item's checkbox is ticked `keep` and the recorded note is reprinted between its notes markers

### Requirement: Item selection and labels are deterministic
The packet build SHALL derive every item's why-needs-a-person labels from recorded state
and SHALL invent no calls: a non-empty `suspectedDefect` → "possible legacy bug: keep or
fix"; confidence below High → "confirm as described" with the rule's SME question; a P0
rule in `coverage.p0Unjudged` → "the P0 panel did not judge this rule". Clean
High-confidence rules SHALL enter only through their group's bulk question
("keep them all?" / "not-sure all"), never individually.

#### Scenario: Clean rules appear only in the bulk question
- **WHEN** a group's five rules are all High-confidence with no defects, SME questions, or unjudged P0s
- **THEN** the packet lists none of them individually and shows one bulk question naming all five ids

#### Scenario: A rule carries two labels
- **WHEN** a P0 rule has both a suspected defect and an unjudged panel flag
- **THEN** its packet item lists both labels

### Requirement: Ingest validates and records word for word
`packet ingest --stdin` SHALL reject, with an `E_PACKET_*` finding naming the item: an
answer for an unknown rule id; a missing or duplicated item marker; more than one checked
box on one item; a checked `change` or `skip` without notes text; and any checkbox outside
the vocabulary. Valid answers SHALL be appended to the run's dispositions store with the
notes captured verbatim; the latest answer per rule SHALL win on read.

#### Scenario: A skip lands with its reason
- **WHEN** ingest reads RULE-014 checked `skip` with the note "dying behavior, the new system replaces it"
- **THEN** the store gains a `skip` entry for RULE-014 whose note is byte-identical to the answered text

#### Scenario: A bare skip is refused
- **WHEN** ingest reads RULE-014 checked `skip` with empty notes
- **THEN** an `E_PACKET_NOTE_REQUIRED` finding names RULE-014 and nothing is recorded

### Requirement: Dispositions are optional steering
The pipeline SHALL run keep-by-default when no store exists. `propose` SHALL warn
`W_PACKET_OPEN` for each group whose flagged rules lack recorded dispositions — a
warning that never blocks. Ids in the store that the run's catalog no longer has SHALL
be reported as stale by `packet status`.

#### Scenario: No packet, no block
- **WHEN** `ds2 run` executes end to end with no dispositions store present
- **THEN** every stage completes and the report carries `W_PACKET_OPEN` warnings for groups with flagged rules

#### Scenario: A stale id is visible
- **WHEN** the store holds an entry for RULE-099 but the run's catalog ends at RULE-035
- **THEN** `packet status` reports RULE-099 as stale and no join counts it

### Requirement: Downstream effects flow through the drafts
A `skip` answer SHALL exclude its rule from the change's requirements and pass it to the
proposal draft as an out-of-scope entry with its recorded reason. A `change` answer
SHALL pass its note to the design draft as an intended decision and SHALL NOT rewrite
the rule's requirement text. A `not-sure` answer SHALL pass to the design draft as a
spec-affecting Open Question. Every disposition SHALL be recorded on its rule's trace
sidecar entry.

#### Scenario: A skipped rule leaves requirements but stays visible
- **WHEN** a group of three rules has one skipped with reason and the change is proposed
- **THEN** the delta spec carries requirements for the two kept rules only, and the proposal's out-of-scope section names the skipped rule with its reason

#### Scenario: A change answer seeds a decision without rewriting
- **WHEN** a rule with a recorded `change` note renders into its change package
- **THEN** the requirement text equals the rule's own specification, and the design draft receives the change note as an intended decision

### Requirement: The tracker gains disposition columns
The tracker SHALL join each run's dispositions store onto items through the same
citation join as the other rungs, SHALL record the disposition on the item's extensible
keys, and SHALL add per-feature `callsNeeded` (flagged rules) and `decided` (flagged
rules with a recorded disposition) to the rollups.

#### Scenario: A decided defect shows in the feature rollup
- **WHEN** a feature's item carries a rule with a suspected defect whose disposition was recorded `keep`
- **THEN** the feature's rollup counts one call needed and one decided, and the item's record carries the disposition

### Requirement: One-shot dispositions
`ds2 packet set <run|target> <key> <keep|change|skip|not-sure> [--note <text>]` SHALL validate as ingest does — a key outside the run's catalog and its reconciled keys is `E_PACKET_UNKNOWN`, a value outside the vocabulary `E_PACKET_VOCAB`, and `change` or `skip` without a note `E_PACKET_NOTE_REQUIRED` — and SHALL append one entry to the run's dispositions store, its note verbatim and its provenance recorded as `set`; the latest answer per key wins.

#### Scenario: A deviation is backed in one command
- **WHEN** `ds2 packet set <target> RULE-003 change --note "count via SQL aggregate, same result"` runs
- **THEN** the run's dispositions store gains a `change` entry for RULE-003 with that note byte-identical and provenance `set`

#### Scenario: A hand key takes a disposition
- **WHEN** `ds2 packet set <target> derive-article-favorites/h1 skip --note "not ported"` runs for a key classified `added`
- **THEN** the store gains a `skip` entry for that key

#### Scenario: A bare skip is refused
- **WHEN** `ds2 packet set <run> RULE-013 skip` runs without `--note`
- **THEN** an `E_PACKET_NOTE_REQUIRED` finding names RULE-013 and nothing is recorded
