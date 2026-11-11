# legacy-port-schema Specification

## Purpose
The openspec workflow a target repo uses for port changes: spec-driven's planning artifacts
plus an acceptance artifact that records what the legacy system does, keyed and cited, with
an apply step that closes a change on parity verdicts rather than ticked tasks — while
target-only work stays on the default schema, untouched by port rules.

## Requirements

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

### Requirement: The bundled schema validates
The bundled `legacy-port` schema SHALL pass `openspec schema validate legacy-port` on openspec 1.15.0, with every template it names present.

#### Scenario: The schema passes openspec's own check
- **WHEN** `openspec schema validate legacy-port` runs in a handed-off target
- **THEN** it reports the schema valid

### Requirement: Acceptance entries are legacy evidence

The `parity` artifact's template SHALL define one section per behavior headed `## <KEY> — <name>`, with `Given:`, `When:`, `Then:`, `Edge cases:`, and `Citation:` lines, the citation being a `path:start-end` range relative to the legacy source root, and optional `Anchor:` (the enclosing function, method or class) and `Also cited:` (further ranges) lines after it. Its instruction SHALL state that an entry changes only to correct what the legacy system does.

#### Scenario: The template carries the entry shape
- **WHEN** `openspec instructions parity --change <change> --json` runs in a handed-off target
- **THEN** its template holds a `## <KEY> — ` heading with `Given:`, `When:`, `Then:`, `Edge cases:`, `Citation:`, `Anchor:` and `Also cited:` lines, and its instruction states the correct-only-what-legacy-does rule

### Requirement: Requirements carry their evidence key
The schema SHALL require every requirement name in a port change to end with its evidence key in parentheses — the `RULE-NNN` id for a derived behavior, `<change-id>/h<N>` for a behavior added by hand — matching exactly one acceptance entry of the same change.

#### Scenario: The specs instruction states the key rule
- **WHEN** `openspec instructions specs --change <change> --json` runs in a handed-off target
- **THEN** its instruction requires a `(RULE-NNN)` or `(<change-id>/h<N>)` suffix on every requirement name and one matching acceptance entry

### Requirement: Evidence and contract stay distinct
The schema's instructions SHALL state that a requirement may differ from its acceptance entry only when a `change` disposition is recorded for that key, and that correcting a misread legacy behavior edits both the acceptance entry and the requirement.

#### Scenario: The instructions state the convention
- **WHEN** `openspec instructions specs --change <change> --json` and `openspec instructions parity --change <change> --json` run in a handed-off target
- **THEN** each instruction names the `change` disposition requirement for a deviation and the edit-both rule for a correction

### Requirement: Apply closes on parity

The schema's apply instruction SHALL direct, per key: read the cited legacy range without modifying it; write the ledger row's named test and see it fail; implement; see it pass and record `green` with the proof command; run `python .derive-spec/parity/harness.py openspec/changes/<change-id>` and pipe its output to `ds2 parity record --stdin .`. It SHALL state that ticked tasks do not close a change; `ds2 parity status .` reporting no missing verdict and no open row does.

#### Scenario: The apply instruction names the loop
- **WHEN** `openspec instructions apply --change <exported-change> --json` runs in a handed-off target
- **THEN** its instruction names, in order, reading the cited range, writing the row's test red, implementing, recording `green` with a proof command, the harness command, `ds2 parity record --stdin .`, and `ds2 parity status .`, and states that ticked tasks do not close the change

### Requirement: Port rules stay out of the default schema
The port's authoring rules SHALL be carried by the `legacy-port` schema's instructions and templates and SHALL NOT appear in the target config's `rules:` map, so a change on the default `spec-driven` schema receives no port rule.

#### Scenario: A target-only change sees no port rule
- **WHEN** `openspec new change add-ci-pipeline` runs in a handed-off target and `openspec instructions proposal --change add-ci-pipeline --json` follows
- **THEN** the change's schema is `spec-driven` and the returned rules name no `RULE-NNN`, evidence key, or acceptance entry

### Requirement: Work without legacy counterpart uses the default
The `legacy-port` proposal instruction SHALL state that a change with no legacy counterpart belongs on the default `spec-driven` schema, not on `legacy-port`.

#### Scenario: The proposal instruction redirects non-port work
- **WHEN** `openspec instructions proposal --change <change> --json` runs for a `legacy-port` change
- **THEN** its instruction names `spec-driven` as the schema for work with no legacy counterpart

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

### Requirement: The specs instruction defines the legacy line
The schema's specs template SHALL show a `**Legacy**:` line between a requirement's description and its first scenario, and its specs instruction SHALL state the line's shape (one per key: key, backticked citation, optional anchor, optional other ranges), that it repeats the key's acceptance entry ranges, that it is evidence and not requirement text, and that correcting a citation updates the line with the entry. The anchor SHALL be allowed on that line only.

#### Scenario: The instruction and template carry the line
- **WHEN** `openspec instructions specs --change <change> --json` runs in a handed-off target
- **THEN** its template holds a `**Legacy**:` line after the requirement text and before `#### Scenario:`, and its instruction states the mirror rule, that the line is not requirement text, and that the legacy anchor may appear on it while internal names stay out of requirement text

#### Scenario: A hand-written change with the line validates
- **WHEN** a hand-written port change's requirement holds a `**Legacy**:` line and a 480-character description
- **THEN** `openspec schema validate legacy-port` and `openspec validate <change> --strict` both pass in the target

### Requirement: Apply checks legacy before implementing
The schema's apply instruction SHALL direct, for a change that has `parity/acts.json`, before any test or implementation of a key: run `python .derive-spec/parity/harness.py openspec/changes/<change-id> --legacy-only`, pipe its output to `ds2 acts record --stdin .`, and read `ds2 acts status .`. It SHALL state that a key with a drafted act needs no action in `act.py`.

#### Scenario: The instruction names the check before the tests
- **WHEN** `openspec instructions apply --change <exported-change> --json` runs in a handed-off target
- **THEN** its instruction names `--legacy-only`, `ds2 acts record --stdin .` and `ds2 acts status .` before the step that writes the tests red

### Requirement: Apply reacts to each legacy result
The apply instruction SHALL direct, per key: on `contradicts`, stop, do not implement to the rule, and either correct the acceptance entry and the requirement to what legacy does or record `ds2 packet set . <key> not-sure` with a note; on `broken` or `missed`, correct the act in `parity/acts.json` or act by hand through `OVERRIDES`, then run the check again; on `holds` or `unchecked`, continue.

#### Scenario: The instruction names the three reactions
- **WHEN** the bundled schema's apply instruction is read
- **THEN** it names `contradicts` with correcting the acceptance entry and the requirement or `not-sure`, names `broken` and `missed` with correcting the act, and names `holds` and `unchecked` with continuing
