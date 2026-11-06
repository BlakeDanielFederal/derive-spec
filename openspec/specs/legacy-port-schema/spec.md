# legacy-port-schema Specification

## Purpose
The openspec workflow a target repo uses for port changes: spec-driven's planning artifacts
plus an acceptance artifact that records what the legacy system does, keyed and cited, with
an apply step that closes a change on parity verdicts rather than ticked tasks — while
target-only work stays on the default schema, untouched by port rules.

## Requirements

### Requirement: The port artifact graph
The bundled `legacy-port` schema SHALL define the artifacts `proposal`, `specs`, `design`, `parity`, and `tasks`, where `parity` generates `tests/acceptance.md` and requires `specs`, `tasks` requires `specs` and `design`, and apply requires `tasks` and `parity` and tracks `tasks.md`.

#### Scenario: An exported change is complete under the port schema
- **WHEN** `openspec status --change <exported-change> --json` runs in a handed-off target
- **THEN** it reports schema `legacy-port`, five artifacts all `done`, and `applyRequires` naming `tasks` and `parity`

#### Scenario: A new port change waits for its evidence
- **WHEN** `openspec new change add-missed-rule --schema legacy-port` runs in a target and only `proposal.md` and a spec file are written
- **THEN** `openspec status --change add-missed-rule --json` reports `parity` as `ready` and the change as not yet applicable

### Requirement: The bundled schema validates
The bundled `legacy-port` schema SHALL pass `openspec schema validate legacy-port` on openspec 1.15.0, with every template it names present.

#### Scenario: The schema passes openspec's own check
- **WHEN** `openspec schema validate legacy-port` runs in a handed-off target
- **THEN** it reports the schema valid

### Requirement: Acceptance entries are legacy evidence
The `parity` artifact's template SHALL define one section per behavior headed `## <KEY> — <name>`, with `Given:`, `When:`, `Then:`, `Edge cases:`, and `Citation:` lines, the citation being a `path:start-end` range relative to the legacy source root. Its instruction SHALL state that an entry changes only to correct what the legacy system does.

#### Scenario: The template carries the entry shape
- **WHEN** `openspec instructions parity --change <change> --json` runs in a handed-off target
- **THEN** its template holds a `## <KEY> — ` heading with `Given:`, `When:`, `Then:`, `Edge cases:`, and `Citation:` lines, and its instruction states the correct-only-what-legacy-does rule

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
The schema's apply instruction SHALL direct reading each cited legacy range without modifying the legacy source, running `python .derive-spec/parity/harness.py openspec/changes/<change-id>`, piping its output to `ds2 parity record --stdin .`, and SHALL state that ticked tasks do not close a change while `ds2 parity status .` does.

#### Scenario: The apply instruction names the loop
- **WHEN** `openspec instructions apply --change <exported-change> --json` runs in a handed-off target
- **THEN** its instruction names the harness command, `ds2 parity record --stdin .`, and `ds2 parity status .`, and states that ticked tasks do not close the change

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
