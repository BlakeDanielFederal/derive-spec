# test-plan-ledger Specification

## Purpose
The test-first ledger of a port change: `tests/test-plan.md` holds one row per spec
scenario of every keyed requirement, pre-written by ds2 from the specs, filled by the
implementer with the test that covers it and the command that proved it, and counted
toward closing the change beside the parity verdicts — without ds2 ever running the
target's code.

## Requirements

### Requirement: The ledger is generated from the spec's scenarios

`ds2 parity prepare`, over a run or a target, SHALL write `tests/test-plan.md` into every change it prepares, with one row per `#### Scenario:` of every requirement whose name ends with an evidence key: columns Key, Requirement, Scenario, Test file, Test name, State, Proof. Generated rows SHALL carry State `red` and empty Test file, Test name and Proof. A keyed requirement with no scenario SHALL get one row with an empty Scenario. Zero runner calls.

#### Scenario: Rows mirror the scenarios
- **WHEN** `ds2 parity prepare <run>` runs over a change whose spec holds `### Requirement: Login rejects a blank email (RULE-033)` with two scenarios
- **THEN** `tests/test-plan.md` holds two rows keyed `RULE-033` naming that requirement and each scenario, each with State `red` and empty Test file, Test name and Proof

#### Scenario: A multi-key requirement gets a row per key
- **WHEN** a requirement name ends with `(RULE-017, RULE-039)` and has one scenario
- **THEN** the ledger holds one row keyed `RULE-017` and one keyed `RULE-039`, both naming the scenario

### Requirement: Filled rows survive a re-prepare

A later prepare SHALL merge into an existing `tests/test-plan.md`: a row whose (Key, Scenario) is still in the specs keeps its Test file, Test name, State and Proof; a scenario with no row is appended as a generated row; a filled row whose scenario is gone is kept and marked orphaned. The banner, column order and Key and Scenario cells are ds2's; every other cell belongs to the implementer and is never overwritten.

#### Scenario: A green row outlives a re-prepare
- **WHEN** the implementer sets RULE-033's first row to `green` with a Proof and `ds2 parity prepare <target>` runs again
- **THEN** that row keeps its Test file, Test name, `green` and Proof byte for byte

#### Scenario: A new scenario joins red
- **WHEN** a third scenario is added to RULE-033's requirement and `ds2 parity prepare <target>` runs
- **THEN** the ledger gains one generated `red` row for it and no other row changes

#### Scenario: A vanished scenario is kept as orphaned
- **WHEN** a scenario with a filled row is deleted from the spec and `ds2 parity prepare <target>` runs
- **THEN** the row stays in the ledger marked orphaned and `ds2 parity status` warns `W_TESTPLAN_ORPHAN` naming the key and scenario

### Requirement: A row counts only with its proof

`ds2 parity status` SHALL count a row as proven only when its State is `green` or `n/a` and its Proof names a command. Every other row — `red`, a `green` or `n/a` with no Proof, or a generated row never filled — SHALL be open. A keyed requirement with no row at all SHALL count as one open row.

#### Scenario: Green without proof stays open
- **WHEN** a row's State is `green` and its Proof cell is empty
- **THEN** `ds2 parity status` lists the row as unproven and the change stays open

#### Scenario: A non-executable scenario proves by a check
- **WHEN** a row's State is `n/a` and its Proof is `openspec validate --strict`
- **THEN** the row counts as proven

### Requirement: Status reports the ledger beside the verdicts

`ds2 parity status` SHALL report per change the rows total, proven, red, unproven, orphaned and the keys with no row, SHALL warn `W_TESTPLAN_OPEN` naming the open rows' keys (exiting 1 when any), and SHALL report `closed: true` for a change only when it has no missing or stale verdict and no open row. The `missing` total and `next` change SHALL be unchanged by the ledger.

#### Scenario: Parity done, tests open
- **WHEN** every key of a change has a current `same` verdict and one ledger row is still `red`
- **THEN** `ds2 parity status --json` reports the change with `missing: []`, one open row, `closed: false`, and warns `W_TESTPLAN_OPEN` naming its key

#### Scenario: Both evidence kinds complete
- **WHEN** every key has a current passing verdict and every row is proven
- **THEN** the change reports `closed: true` and no `W_TESTPLAN_*` finding

#### Scenario: A change with no ledger
- **WHEN** a target still on schema version 1 holds a change with no `tests/test-plan.md`
- **THEN** `ds2 parity status <target>` reports every key of that change as having no row, warns `W_TESTPLAN_OPEN`, and still reports its verdicts as before

### Requirement: An unreadable ledger is reported, never rewritten

A `tests/test-plan.md` whose table cannot be parsed — a header with other columns, a row with a State outside `red`, `green`, `n/a`, or a Key that is not an evidence key — SHALL make `ds2 parity status` report `E_TESTPLAN` naming the file and line and exit 2 for that command, and SHALL make `ds2 parity prepare` keep the file byte-identical and report the same finding.

#### Scenario: A misspelled state
- **WHEN** a row's State cell reads `grean`
- **THEN** `ds2 parity status` reports `E_TESTPLAN` naming `tests/test-plan.md` and the row's line and exits 2

#### Scenario: Prepare does not repair by overwriting
- **WHEN** `ds2 parity prepare <target>` runs over a change whose ledger has an unparseable row
- **THEN** the ledger keeps its sha256, `E_TESTPLAN` is reported, and the change's `parity/scenarios.json` is still written

### Requirement: ds2 never runs the target's tests

No ds2 command SHALL execute a Proof command, a test file, or any program of the target repo; the ledger's State and Proof are the implementer's record, and closure reads them as written.

#### Scenario: Status is read-only
- **WHEN** `ds2 parity status <target>` runs over a ledger whose Proof cells name `pytest -q`
- **THEN** no process is spawned and the target's files keep their sha256
