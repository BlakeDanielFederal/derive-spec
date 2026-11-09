# Spec Delta

## ADDED Requirements

### Requirement: Config edits never leave an unparseable config
Every edit handoff makes to the target's `openspec/config.yaml` SHALL leave a file that parses to exactly the intended merge of the old config and handoff's keys. When an edit cannot be written that way, handoff SHALL leave the config byte-identical and warn `W_HANDOFF_KEPT` naming each key it did not write.

#### Scenario: A flow-style operations block
- **WHEN** the target config is `schema: spec-driven` followed by `operations: {` on its own line, an `apply: {guidance: [x]}` line, and a closing `}`, and handoff runs
- **THEN** the config still parses afterwards, holding the appended guidance, or keeps its sha256 with `W_HANDOFF_KEPT` naming `operations`

#### Scenario: A document-end marker
- **WHEN** the target config ends with a `...` line and handoff adds `context`
- **THEN** the written config parses, and its `context` is the one handoff wrote

### Requirement: Absent harness files follow the run's set
For a harness or adapter file absent from the target, handoff SHALL write the current template for the target's interface when every harness and adapter file of the run is a text ds2 shipped, and the run's file as the run holds it otherwise.

#### Scenario: A first export installs the target's templates
- **WHEN** a run whose harness and stub adapters are an older shipped set is exported for the first time into a target whose config declares `parity.interface: http`
- **THEN** the target's harness and adapters are the current HTTP templates

#### Scenario: A first export keeps a filled set whole
- **WHEN** a run whose adapters were filled in by the operator is exported for the first time
- **THEN** the target's harness and adapters are byte-identical to the run's

### Requirement: An adopted change's acceptance banner is re-stamped
When an adopted change's `tests/acceptance.md` begins with the `ds2 parity prepare` banner, handoff SHALL replace that banner with the handoff banner exported changes carry, and SHALL write no other line of the file.

#### Scenario: A hand-copied change still carries the prepare banner
- **WHEN** a target holds `derive-article-comments`, copied by hand from the run with its `DO NOT EDIT` prepare banner, and `ds2 handoff export <run> --into <target>` adopts it
- **THEN** its `tests/acceptance.md` starts with the handoff banner naming the run id, contains no `DO NOT EDIT`, and every line after the banner is unchanged

## MODIFIED Requirements

### Requirement: Exported changes are write-once
A change directory that already exists in the target SHALL never be overwritten or merged; the only writes into one are the schema line and the acceptance banner of a change being adopted. A repeated handoff SHALL export only change ids not yet in the target and list the rest as kept.

#### Scenario: An in-place fix survives a repeated handoff
- **WHEN** the operator edits a requirement in an exported change and handoff runs again
- **THEN** the edit is unchanged, the change is listed as kept, and the command exits 0

#### Scenario: A newly passed change is exported later
- **WHEN** a change that failed its gate at the first handoff is repaired, passes, is prepared, and handoff runs again
- **THEN** only that change is exported and the earlier exports are listed as kept

### Requirement: Changes already in the target are adopted
When `ds2 handoff export` finds a gate-passed change of the run already present in the target — under `openspec/changes/<change-id>/` or `openspec/changes/archive/<date>-<change-id>/` — that the run's handoff record does not list, it SHALL adopt it: rewrite only the schema line of its `.openspec.yaml` to `legacy-port` (keeping every other key) and add it to the record marked adopted, with the sha256 of each of its files after adoption. Beyond that, only its acceptance banner SHALL be written.

#### Scenario: A hand-copied port is adopted
- **WHEN** a target already holds `derive-article-comments` (active, `schema: spec-driven`) and `archive/2026-11-04-derive-article-tagging`, neither listed in the run's record, and `ds2 handoff export <run> --into <target>` runs
- **THEN** both `.openspec.yaml` files read `schema: legacy-port` with their `created` dates kept, the record lists both as adopted, the payload lists them under adopted, and every file other than `.openspec.yaml` and `tests/acceptance.md` in both directories keeps its sha256

#### Scenario: Adoption happens once
- **WHEN** handoff runs again over the same target
- **THEN** both changes are listed as kept, not adopted, and nothing in them is written


### Requirement: The harness is exported write-once
Handoff SHALL write each parity harness and adapter file that is absent from `<target>/.derive-spec/parity/`. A target set whose harness and adapters are all texts ds2 shipped SHALL be replaced with the current templates for the target's interface (its own declaration, else the run's). Otherwise handoff SHALL keep the whole set and warn `W_PARITY_HARNESS_KEPT` naming each edited file, unless the harness is already that template.

#### Scenario: A filled-in adapter survives
- **WHEN** the operator filled in `.derive-spec/parity/adapters/` files in a target whose harness an earlier ds2 shipped, and handoff runs again
- **THEN** those files are unchanged and are listed as kept, and handoff warns `W_PARITY_HARNESS_KEPT` naming them

#### Scenario: Filled adapters under the current harness raise no warning
- **WHEN** the target's harness is the current template for its interface, the operator filled in its adapters, and handoff runs again
- **THEN** those files are unchanged and are listed as kept, and handoff reports no `W_PARITY_HARNESS_KEPT`

#### Scenario: An unedited exported harness follows the run
- **WHEN** the target holds the harness and adapters exactly as an earlier handoff exported them, the run was since prepared with `--interface http`, and handoff runs again
- **THEN** the target's harness and stub adapters are byte-identical to the run's, and each is listed as written
