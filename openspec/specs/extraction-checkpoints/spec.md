# extraction-checkpoints Specification

## Purpose
The extract stage's live catalog contract: progress written at every barrier so a reader
can watch extraction happen, without a second owner of catalog semantics and without an
unstable rule id ever reaching a downstream consumer.

## Requirements

### Requirement: The catalog is checkpointed at every barrier
The extract stage SHALL write `analysis/rules_result.json` after every barrier — an extractor batch or lens round, a referee batch, a consolidation chunk, each P0 rule's panel pair, and the data-objects call — marked `partial: true` with a `progress` block: phase, round, shards done and total, counts of candidate, confirmed, rejected and unverified rules, P0 rules judged and total, the mined file list, calls, cost, and an updated-at stamp. Each write SHALL be atomic.

#### Scenario: Progress is visible mid-run
- **WHEN** a lens round's extractor calls and their referee batches have completed and the P0 panel is running
- **THEN** `rules_result.json` has `partial: true`, `progress.phase` is `p0-panel`, and `progress.confirmed` equals the number of rules the referees have confirmed so far

#### Scenario: A reader never sees a torn checkpoint
- **WHEN** a checkpoint is being written while `tracker build` reads the file
- **THEN** the reader gets either the previous checkpoint or the new one, never a partial document

### Requirement: Ids and rendered cards exist only at completion
A partial checkpoint SHALL carry no `RULE-NNN` ids (`ruleId` null on every rule), and `BUSINESS_RULES.md` and `DATA_OBJECTS.md` SHALL be written only when the stage completes — the moment ids are assigned once, in renderer order, and `partial` becomes false.

#### Scenario: A checkpoint has no ids
- **WHEN** `rules_result.json` is read while `partial` is true
- **THEN** no rule carries a `ruleId` and no `BUSINESS_RULES.md` exists for that run

#### Scenario: Completion assigns ids once
- **WHEN** the extract stage completes
- **THEN** `rules_result.json` has `partial: false`, every confirmed rule carries a `RULE-NNN` id in renderer order, and `BUSINESS_RULES.md` is rendered with the `### RULE-NNN:` headings

### Requirement: The stage status reflects progress and resume stays exact
The run's `state.json` SHALL record the extract stage as `running` from the first checkpoint and `done` at completion. The pipeline SHALL never read a checkpoint back: on resume the catalog is rebuilt from the journal and the first new checkpoint replaces the old one, with call order and call hashes unchanged.

#### Scenario: A resumed run supersedes its checkpoint
- **WHEN** a run stopped mid-extraction is resumed with `ds2 resume <out>`
- **THEN** completed calls replay from the journal without re-spending, and the next barrier writes a checkpoint that supersedes the stopped run's

#### Scenario: Status moves to running
- **WHEN** the first checkpoint of a run is written
- **THEN** `ds2 status <out>` reports the extract stage as `running`

### Requirement: Id-keyed consumers refuse a partial catalog
`ds2 group`, `ds2 propose`, `ds2 packet build`, `ds2 packet ingest`, and `ds2 parity prepare` SHALL refuse a partial catalog with `E_EXTRACT_PARTIAL` (exit 2, naming the current phase) and write nothing; `ds2 status` and `ds2 report` SHALL render a partial catalog as partial with its progress counts.

#### Scenario: Grouping a checkpoint is refused
- **WHEN** `ds2 group <out>` runs while `rules_result.json` is `partial: true`
- **THEN** the command exits 2 with `E_EXTRACT_PARTIAL` naming the phase and no `GROUPINGS.json` is written

#### Scenario: Status shows live counts
- **WHEN** `ds2 status <out>` runs mid-extraction
- **THEN** the output names the phase and the candidate, confirmed, and rejected counts from the checkpoint

#### Scenario: Redrafting over a checkpoint is refused
- **WHEN** `ds2 propose <out> --only payroll-guards --redraft` runs while `rules_result.json` is `partial: true` beside an earlier `GROUPINGS.json`
- **THEN** the command exits 2 with `E_EXTRACT_PARTIAL`, makes no runner call, and the change directory keeps its files

#### Scenario: Ingesting over a checkpoint is refused
- **WHEN** `ds2 packet ingest --stdin <out>` runs while `rules_result.json` is `partial: true`
- **THEN** the command exits 2 with `E_EXTRACT_PARTIAL`, not `E_PACKET_UNKNOWN`, and the dispositions store is unchanged
