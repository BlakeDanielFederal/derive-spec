# Spec Delta

## Purpose

Asks a person, statement by statement, whether each extracted behavior should exist in the
future system — keep, change, skip, or not sure — through a generated packet whose answers
are recorded as product decisions that the proposal, the specs and the tracker then follow.

## ADDED Requirements

### Requirement: Packets are generated and marker-driven
`packet build` SHALL generate a markdown packet listing, per statement needing a call, its id,
title, requirement, and a label naming why it needs a person. The packet SHALL carry
do-not-edit markers around every machine-read part, checkbox lines for `keep`, `change`,
`skip` and `not sure`, and a notes region whose text is captured word for word. Rebuilding a
packet for the same scope SHALL keep any already-recorded answers checked.

#### Scenario: A judged package gets its calls
- **WHEN** `packet build --module order --fp place-order` runs after judge and referee on a package whose statements carry one grounded suspected defect and one contradicted verdict
- **THEN** the packet lists both statements with their labels and checkboxes, and no others

#### Scenario: Rebuild keeps answered items
- **WHEN** a packet is rebuilt after one statement's keep answer was ingested
- **THEN** that item's checkbox is ticked `keep` and the recorded note is shown between its markers

### Requirement: Item labels are deterministic
The packet build SHALL derive every item's why-needs-a-person label from recorded state, and
SHALL invent no calls: a grounded `suspected_defect` → "possible legacy bug: keep or fix";
a judge verdict of `partially_supported` or `contradicted` → "confirm as described"; an
unresolved referee or panel dispute → "two readers disagree"; a draft-only `absence` claim →
"absence claim, unproven". Clean supported statements SHALL enter only when grouped into a
stated business question.

#### Scenario: Clean statements stay out of a per-slice packet
- **WHEN** a package's five statements are all supported, undisputed, with no defects or absence claims
- **THEN** the per-slice packet lists none of them individually, and states the package needs no individual calls

### Requirement: Ingest validates and records word for word
`packet ingest --stdin` SHALL reject, with a finding naming the item, an answer for an
unknown statement id, a marker the answerer edited, or a checkbox outside the vocabulary.
Valid answers SHALL record, on the statement's disposition: the answer, the note verbatim,
who answered, and a history sequence; the latest answer per statement SHALL win. Ingested
answers SHALL NOT change any statement's status, text, or review mark.

#### Scenario: A tampered packet is refused
- **WHEN** an ingested packet is missing an item's closing marker
- **THEN** ingest reports the finding naming the item, records nothing from that packet, and exits 1

#### Scenario: Notes are kept verbatim
- **WHEN** an answer's note reads "lean cases only; confirm with Ana 2026-11-10"
- **THEN** the recorded disposition's note is byte-identical

### Requirement: Dispositions are a separate store
Dispositions SHALL be stored apart from review marks and SHALL NOT alter them: a review
mark answers whether a statement is grounded; a disposition answers whether its behavior
belongs in the future system. `--json` output SHALL report each live statement's current
disposition or none.

#### Scenario: Both records coexist
- **WHEN** a statement carries review mark `accepted` and disposition `skip`
- **THEN** the review mark is unchanged, the statement stays in the ledger, and both values are reported separately

### Requirement: Skip is auditable and excluded from requirements
A statement with disposition `skip` SHALL stay in the ledger, SHALL NOT render as a
requirement, and the proposal's out-of-scope section SHALL list it with its recorded reason.
The statement SHALL be reported among the package's deliberately dropped statements.

#### Scenario: A skipped behavior is visible in the proposal
- **WHEN** a package's one statement is skipped with the note "dead feature since 2019"
- **THEN** `render` produces no requirement for it, and the proposal lists it under out of scope with that note

### Requirement: Change seeds a decision and never edits the statement
A disposition of `change` with its note SHALL seed a proposal decision on the next
`proposal submit` when no decision covers the statement: the decision SHALL carry the note as
its context, with options and `if_unanswered` like every decision. The statement's text,
verdicts and marks SHALL NOT change.

#### Scenario: A change answer becomes a pending decision
- **WHEN** a statement is dispositioned `change` with the note "the new system must use ISO dates"
- **THEN** the stored plan gains a decision citing the statement, and the rendered proposal marks the requirement as pending that decision

### Requirement: Not-sure feeds the deferred questions
A disposition of `not-sure` SHALL feed the plan's deferred questions with the note as the
question's context, flagged `spec_affecting` so the rendered spec marks the requirement as
open.

#### Scenario: An undecided behavior stays visibly open
- **WHEN** a statement is dispositioned `not sure` with a note
- **THEN** the plan carries a spec-affecting deferred question naming it, and the proposal check reports it as open

### Requirement: Open calls block the finished package
`proposal check` SHALL warn `P_PACKET_OPEN`, with the count, when live statements of the
package have no recorded disposition. Submitting a plan whose package still has undecided
items SHALL fail with `E_PACKET_OPEN` naming them, exactly as unanswered gaps do.

#### Scenario: A package cannot finish while calls are open
- **WHEN** `proposal submit` receives a plan for a package with two undispositioned live statements
- **THEN** the submit is refused with `E_PACKET_OPEN` naming both ids

### Requirement: The tracker reports calls per slice
`tracker build` SHALL add each item's disposition to the data view, and per-slice rollups
SHALL report calls needed and calls decided beside the coverage ladder.

#### Scenario: A half-decided slice
- **WHEN** a slice's packet listed four calls and one has been ingested
- **THEN** the slice's rollup reports four needed and one decided, and the three open items are visible in the data view