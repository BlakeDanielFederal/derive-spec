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
Every packet label SHALL come from recorded state, inventing no calls: a `suspectedDefect` → "possible legacy bug: keep or fix"; below-High confidence → "confirm as described" with the SME question; a P0 in `coverage.p0Unjudged` → "the P0 panel did not judge this rule"; a current legacy `contradicts` → "legacy contradicts this rule" with its reason; carried answers or judgments → "carried from run <run-id>". Every other unanswered rule SHALL enter only through its group's bulk question.

#### Scenario: Clean rules appear only in the bulk question
- **WHEN** a group's five rules are all High-confidence with no defects, SME questions, or unjudged P0s, and none carries anything from a prior run
- **THEN** the packet lists none of them individually and shows one bulk question naming all five ids

#### Scenario: A rule carries two labels
- **WHEN** a P0 rule has both a suspected defect and an unjudged panel flag
- **THEN** its packet item lists both labels

#### Scenario: A carried clean rule is listed on its own
- **WHEN** a clean High-confidence rule matches a prior run's answered rule
- **THEN** it is listed individually with the label "carried from run <run-id>" and left out of its group's bulk question

#### Scenario: A contradicted clean rule is listed on its own
- **WHEN** the legacy check's newest evidence for a clean High-confidence rule is `contradicts` with the reason "legacy answered 422"
- **THEN** `packet build` and `packet items` list it individually with the label "legacy contradicts this rule: legacy answered 422", `packet status` counts it as a call needed, and once newer evidence `holds` it returns to the bulk question

#### Scenario: An unreadable evidence store is never read as no contradiction
- **WHEN** the run's `.derive-spec/evidence.json` cannot be read
- **THEN** `packet build`, `packet items` and `packet status` exit 2 with `E_CONFIG` naming the store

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
keys under the run-qualified rule id, and SHALL add per-feature `callsNeeded` (rules
needing a call: flagged, or carrying from a prior run) and `decided` (those with a recorded
disposition) to the rollups.

#### Scenario: A decided defect shows in the feature rollup
- **WHEN** a feature's item carries a rule with a suspected defect whose disposition was recorded `keep`
- **THEN** the feature's rollup counts one call needed and one decided, and the item's record carries the disposition

#### Scenario: A carried call is counted
- **WHEN** a feature's item is cited by a clean rule of run B that carries an answer from run A, not yet ingested
- **THEN** the feature's rollup counts one call needed and none decided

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

### Requirement: Answers recorded after propose can be drafted in
`ds2 propose <run> --only <slug> --redraft` SHALL remove that group's change directory and its recorded change state and draft the change again from the current dispositions, replaying unchanged runner calls from the journal; it SHALL refuse with exit 2, changing nothing, without `--only`, and with `E_HANDOFF_FROZEN` for a handed-off run.

#### Scenario: A late answer reaches the draft
- **WHEN** a gate-passed change's rule RULE-003 gets a `skip` answer after propose, and `ds2 propose <run> --only payroll-guards --redraft` runs
- **THEN** the re-drafted change's proposal names RULE-003 out of scope, the run's other change directories keep their sha256, and calls whose prompts did not change replay from the journal

#### Scenario: A frozen run is not redrafted
- **WHEN** `ds2 propose <run> --only payroll-guards --redraft` runs over a handed-off run
- **THEN** it exits 2 with `E_HANDOFF_FROZEN` and every change file keeps its sha256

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

### Requirement: Packet items are available as data
`ds2 packet items <run> [--group <slug>] [--carry-from <run>] [--json]` SHALL report the items `packet build` would write — per item `key`, `group`, `name`, `given`, `when`, `then`, `labels`, `disposition` (latest or null), `carried` (matched prior answers with their agreement) and `evidence` (current legacy evidence or null) — plus the clean rules per group, writing nothing. It SHALL refuse a partial catalog (`E_EXTRACT_PARTIAL`) and an ungrouped run (`E_CONFIG`) like `packet build`.

#### Scenario: Items match the packet
- **WHEN** `ds2 packet items <run> --json` and `ds2 packet build <run>` run over the same run
- **THEN** the item keys equal the packet's `ds2:item:` ids in order, each item's `labels` equal the packet's flag lines for it, and no file under the run changed after `packet items`

#### Scenario: Carried answers ride along
- **WHEN** `ds2 packet items <run-B> --carry-from <run-A> --json` runs where RULE-003 of B matches an answered rule of A
- **THEN** B's RULE-003 item lists the A rule with its disposition and note and `agree: true`, and `.derive-spec/carry.json` is written exactly as `packet build --carry-from` writes it

#### Scenario: Legacy evidence rides along
- **WHEN** the run's evidence store holds a current `contradicts` for RULE-014 and the run has no evidence for RULE-020
- **THEN** RULE-014's item carries `evidence.legacy: "contradicts"` and RULE-020's carries `evidence: null`, and a run with no acts or evidence store reports `evidence: null` for every item without reading either store

#### Scenario: Options from the config file
- **WHEN** `derive-spec.yaml` sets `output_dir: runs/flask` and `packet.group: auth` and `ds2 packet items --json` runs with no arguments
- **THEN** the items of group `auth` in `runs/flask` are reported, exactly as `ds2 packet items runs/flask --group auth --json` reports them
