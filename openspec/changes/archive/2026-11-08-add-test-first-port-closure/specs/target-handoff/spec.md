# Spec Delta

## MODIFIED Requirements

### Requirement: Operations guidance names the parity loop
Handoff SHALL ensure the target config's `operations.apply.guidance` names working in `openspec/INDEX.md` order, writing each ledger row's test red before its implementation, the harness command, and piping its output to `ds2 parity record --stdin .`, and that `operations.archive.guidance` names archiving a `legacy-port` change only when `ds2 parity status .` reports no missing verdict and no open test-plan row for it. The `rules:` map SHALL gain no entry.

#### Scenario: Apply instructions carry the guidance
- **WHEN** `openspec instructions apply --change <exported-change> --json` runs in a handed-off target
- **THEN** its operation guidance names `openspec/INDEX.md`, `tests/test-plan.md`, `python .derive-spec/parity/harness.py`, and `ds2 parity record --stdin .`, and `openspec instructions archive --change <exported-change> --json` names `ds2 parity status .` and the open-row condition

#### Scenario: An earlier target gains only the new entries
- **WHEN** `ds2 handoff export` runs again into a target whose config already holds the version-1 guidance entries
- **THEN** the missing entries are appended and the existing ones keep their text

### Requirement: The target points back to the run
Handoff SHALL write `<target>/.derive-spec/run.json` with the run path, run id, legacy source root, and the legacy commit recorded at run start (`legacyCommit`, empty when the source was not a git work tree), and SHALL ensure the target's `.gitignore` lists `.derive-spec/run.json`. No other file handoff writes into the target SHALL contain the run path or the legacy source root.

#### Scenario: Machine-local paths stay out of committed files
- **WHEN** handoff completes
- **THEN** `.derive-spec/run.json` holds the run path, legacy source root and `legacyCommit`, `.gitignore` lists it, and no other file handoff wrote contains either path

#### Scenario: A run without a recorded commit
- **WHEN** a run started before commits were recorded is exported
- **THEN** `.derive-spec/run.json` carries `legacyCommit: ""` and the export reports no finding for it

## ADDED Requirements

### Requirement: The exported ledger is write-once
`ds2 handoff export` SHALL copy each exported change's `tests/test-plan.md` with the change and SHALL never overwrite one already in the target; a change exported before the ledger existed SHALL gain one only through `ds2 parity prepare <target>`.

#### Scenario: A filled ledger survives a re-export
- **WHEN** the implementer has filled rows in a target change's `tests/test-plan.md` and `ds2 handoff export` runs again
- **THEN** the target's ledger keeps its sha256 and the export reports the change as kept

### Requirement: The schema upgrade reaches untouched targets
A target whose installed `legacy-port` copy matches what handoff last wrote SHALL receive version 2 on the next export; a target whose copy was edited SHALL keep it with `W_HANDOFF_KEPT`, and its changes SHALL still validate and reconcile.

#### Scenario: An untouched copy is upgraded
- **WHEN** `ds2 handoff export` runs into a target whose schema files match the record's hashes
- **THEN** `openspec schema validate legacy-port` in the target reports version 2 valid and `openspec status` for an exported change lists `test-plan` and `verify`

#### Scenario: An edited copy stays
- **WHEN** the target's `schema.yaml` was hand-edited
- **THEN** the export keeps every schema file, reports `W_HANDOFF_KEPT`, and `ds2 handoff check` runs with no key finding caused by the schema version
