# Spec Delta

## MODIFIED Requirements

### Requirement: The port artifact graph
The bundled `legacy-port` schema SHALL be `version: 2` and SHALL define the artifacts `proposal`, `specs`, `design`, `parity`, `test-plan`, `tasks`, and `verify`, where `parity` generates `tests/acceptance.md` and requires `specs`, `test-plan` generates `tests/test-plan.md` and requires `specs` and `parity`, `tasks` requires `specs` and `design`, `verify` generates `tests/verify.md` and requires `tasks` and `test-plan`, and apply requires `tasks`, `parity` and `test-plan` and tracks `tasks.md`.

#### Scenario: An exported change is complete under the port schema
- **WHEN** `openspec status --change <exported-change> --json` runs in a handed-off target
- **THEN** it reports schema `legacy-port`, the artifacts `proposal`, `specs`, `design`, `parity`, `test-plan` and `tasks` all `done`, `verify` ready, and `applyRequires` naming `tasks`, `parity` and `test-plan`

#### Scenario: A new port change waits for its evidence
- **WHEN** `openspec new change add-missed-rule --schema legacy-port` runs in a target and only `proposal.md` and a spec file are written
- **THEN** `openspec status --change add-missed-rule --json` reports `parity` as `ready`, `test-plan` as `blocked`, and the change as not yet applicable

#### Scenario: Apply waits for the ledger
- **WHEN** a port change has `proposal.md`, specs, `design.md`, `tests/acceptance.md` and `tasks.md` but no `tests/test-plan.md`
- **THEN** `openspec instructions apply --change <change> --json` reports the change blocked, naming `test-plan` as missing

### Requirement: Acceptance entries are legacy evidence
The `parity` artifact's template SHALL define one section per behavior headed `## <KEY> — <name>`, with `Given:`, `When:`, `Then:`, `Edge cases:`, and `Citation:` lines, the citation being a `path:start-end` range relative to the legacy source root, and optional `Anchor:` (the enclosing function, method or class) and `Also cited:` (further ranges) lines after it. Its instruction SHALL state that an entry changes only to correct what the legacy system does.

#### Scenario: The template carries the entry shape
- **WHEN** `openspec instructions parity --change <change> --json` runs in a handed-off target
- **THEN** its template holds a `## <KEY> — ` heading with `Given:`, `When:`, `Then:`, `Edge cases:`, `Citation:`, `Anchor:` and `Also cited:` lines, and its instruction states the correct-only-what-legacy-does rule

### Requirement: Apply closes on parity
The schema's apply instruction SHALL direct, per key: read the cited legacy range without modifying it; write the ledger row's named test and see it fail; implement; see it pass and record `green` with the proof command; run `python .derive-spec/parity/harness.py openspec/changes/<change-id>` and pipe its output to `ds2 parity record --stdin .`. It SHALL state that ticked tasks do not close a change; `ds2 parity status .` reporting no missing verdict and no open row does.

#### Scenario: The apply instruction names the loop
- **WHEN** `openspec instructions apply --change <exported-change> --json` runs in a handed-off target
- **THEN** its instruction names, in order, reading the cited range, writing the row's test red, implementing, recording `green` with a proof command, the harness command, `ds2 parity record --stdin .`, and `ds2 parity status .`, and states that ticked tasks do not close the change

## ADDED Requirements

### Requirement: The test-plan artifact is the test-first ledger
The `test-plan` artifact's template SHALL define a table with the columns Key, Requirement, Scenario, Test file, Test name, State, Proof, and its instruction SHALL state that ds2 generates the Key, Requirement and Scenario cells from the specs, that the implementer fills the rest before writing any implementation code, that State is `red` until the named test passes, `green` once it does, or `n/a` for a scenario proven by a mechanical check, and that Proof is the exact command that passed.

#### Scenario: The instruction states the ledger rules
- **WHEN** `openspec instructions test-plan --change <change> --json` runs in a handed-off target
- **THEN** its template holds the seven column headers and its instruction names `red`, `green`, `n/a`, the proof command, and writing the test before the code

### Requirement: The verify artifact audits both kinds of evidence
The `verify` artifact's instruction SHALL direct, after apply: run the harness and pipe its output to `ds2 parity record --stdin .`; run `ds2 parity status . --json`; run the target's full test suite and record its exact command and result; and end `tests/verify.md` with one line, `DECISION: PASS` or `DECISION: FAIL`, where PASS requires no missing verdict, no open row, and a recorded passing suite run.

#### Scenario: The verify instruction names its checks
- **WHEN** `openspec instructions verify --change <change> --json` runs in a handed-off target
- **THEN** its instruction names the harness command, `ds2 parity record --stdin .`, `ds2 parity status . --json`, the full-suite run, and the `DECISION:` line

#### Scenario: Verify is not an apply prerequisite
- **WHEN** `openspec status --change <change> --json` runs for a port change with no `tests/verify.md`
- **THEN** `applyRequires` does not name `verify`

### Requirement: Scenarios need a trigger and an outcome
The schema's `specs` instruction SHALL carry upstream `spec-driven` 1.16.1's rule that every scenario has a WHEN or GIVEN step and a THEN step, and that `openspec validate --strict` fails a scenario without them.

#### Scenario: The ported line is present
- **WHEN** `openspec instructions specs --change <change> --json` runs in a handed-off target
- **THEN** its instruction states that every scenario needs a WHEN/GIVEN step and a THEN step
