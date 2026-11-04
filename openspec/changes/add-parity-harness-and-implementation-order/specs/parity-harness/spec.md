# Spec Delta

## Purpose

Witnesses that the rebuilt system behaves like the legacy one: identical seeded data on both
stacks, the same user action on each, and outcomes that reduce each database snapshot to what
one verified statement expects — generated from the proposal packages, run by the project's
runtime through adapters, and recorded where every other check already lands.

## ADDED Requirements

### Requirement: Render generates per-package parity artifacts
`render` SHALL write, into each proposal package's directory, a `parity/` skeleton containing
`scenarios.json` generated one-to-one from the package's accepted statements' WHEN/THEN
scenarios — key = statement id + scenario name, the WHEN seeding an act skeleton and the THEN
becoming the `expected` outcome — and a `seed.sql` generated from the tables the package's
evidence touches, with a declared reserved-id range.

#### Scenario: A package's scenarios mirror its statements
- **WHEN** a package with two accepted statements of three scenarios each renders
- **THEN** `scenarios.json` holds six entries keyed by statement id and scenario name, each carrying an act skeleton and an `expected` taken from its THEN

#### Scenario: Seeds stay inside touched tables
- **WHEN** a `seed.sql` is recorded whose insert touches a table the package's evidence does not
- **THEN** recording reports `E_SEED_TABLE_UNTOUCHED` naming the table and rejects the seed

### Requirement: One harness, workspace-central
`render` SHALL ship one generic harness into the workspace (`.derive-spec/parity/`): a runner
that iterates scenarios, acts through adapters, snapshots the databases, reduces each snapshot
to what the scenario decides, compares, and emits verdicts JSON — plus adapter stubs for the
seams a project fills in (form-login client, JWT client, Oracle and PostgreSQL readers, align).
Per-package artifacts SHALL stay inside each package's own `parity/` directory.

#### Scenario: The harness runs without bespoke forks
- **WHEN** two packages render in one workspace
- **THEN** both packages share the single harness and adapter seam, and each package's `parity/` directory holds only its scenarios and seed

### Requirement: Verdicts are recorded, not executed, by the CLI
`parity record --stdin` SHALL validate scenario keys against the package and the verdict
vocabulary `same` / `meets` / `expected_diff` / `failed`, and SHALL store verdicts as additive
`parity` records on the ledger entries with run id and date. Invalid keys or verdicts SHALL be
`E_PARITY_*` findings. The CLI SHALL NOT execute the harness, log into systems, or drive
databases — execution stays with the project's runtime via the adapters.

#### Scenario: A verdict lands on its statement
- **WHEN** `parity record` ingests a `same` verdict for statement S's scenario "refuses stale"
- **THEN** S's ledger entry carries a `parity` record naming the scenario, verdict, run id and date

#### Scenario: A foreign key is rejected
- **WHEN** `parity record` ingests a verdict for a scenario key the package does not define
- **THEN** an `E_PARITY_*` finding names the key and nothing is recorded

### Requirement: Parity gates as a warning, closes as an obligation
`proposal check` SHALL warn `P_PARITY_MISSING` when a package's live statements lack parity
results, without blocking; `handoff` SHALL close scenario obligations on parity verdicts. A
scenario's task SHALL close only on a parity pass or a recorded expected difference.

#### Scenario: Missing parity degrades gracefully
- **WHEN** `proposal check` runs on a package whose statements have no parity results
- **THEN** it reports `P_PARITY_MISSING` per statement and completes without error

### Requirement: Outcomes are database state
Parity comparison SHALL reduce outcomes to database state of tables the package's evidence
touches. HTTP status codes and message text SHALL NOT count as outcomes: the ported response
catalog is intentionally different, and statement text grounds the spec, not the wire.

#### Scenario: Same data, different message text
- **WHEN** both stacks produce the same row changes but different response messages
- **THEN** the comparison records `same`

### Requirement: Connection profiles are environment references
The output root's `openspec/config.yaml`, written by render only when absent, SHALL carry the
harness location, the run command, connection profiles as env-var references (never secrets in
files), the per-package selection rule ("your package's own parity/ directory"), and the task
validation rule. When the file exists, render SHALL append missing parity keys under the
workspace lock instead of overwriting.

#### Scenario: An edited config is never clobbered
- **WHEN** render runs over a root whose `config.yaml` already carries hand-edited context
- **THEN** the file keeps its edits and gains only the missing parity keys

### Requirement: expected_diff waits for dispositions
The `expected_diff` verdict SHALL ship in the vocabulary but remain unusable by convention
until disposition packets record the amendment a difference is expected by — until then a
genuine difference is `failed`, never explained.

#### Scenario: An unexplained difference fails
- **WHEN** a recorded verdict is `expected_diff` with no disposition-backed expectation
- **THEN** the package's validation treats the scenario as failing, not explained