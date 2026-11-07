# Spec Delta

## ADDED Requirements

### Requirement: Handoff commands form a group
`ds2 handoff` SHALL be a command group whose subcommands are `export` (copying a run into a target) and `check` (reconciling a target with its run); invoking `ds2 handoff <run> --into <target>` without a subcommand SHALL be a usage error that exits 2 and writes nothing.

#### Scenario: The group lists its subcommands
- **WHEN** `ds2 handoff --help` runs
- **THEN** its output lists `export` and `check`

#### Scenario: The old form is refused
- **WHEN** `ds2 handoff <run> --into <target>` runs
- **THEN** it exits 2 and the target and the run are unchanged

## MODIFIED Requirements

### Requirement: Handoff exports gate-passed changes
`ds2 handoff export <run> --into <target>` SHALL copy every gate-passed change of the run, whole, to `<target>/openspec/changes/<change-id>/`, with the copy's `.openspec.yaml` naming the `legacy-port` schema. The run's own change directories SHALL stay byte-for-byte unchanged.

#### Scenario: Gate-passed changes land in the target
- **WHEN** `ds2 handoff export <run> --into <target>` runs over a run with three gate-passed changes into a directory with no `openspec/`
- **THEN** the target holds those three change directories, each with `proposal.md`, `specs/`, `design.md`, `tasks.md`, `tests/acceptance.md`, and `parity/`, and each `.openspec.yaml` reads `schema: legacy-port`

#### Scenario: The run copy is untouched
- **WHEN** a handoff completes
- **THEN** every file under `<run>/openspec/changes/` has the same sha256 it had before the handoff

### Requirement: Handoff refuses an unusable target
Handoff SHALL refuse with `E_HANDOFF_TARGET`, writing nothing and exiting 2, when the target is not an existing directory, when it is the run directory or lies inside it or contains it, when the target's `.derive-spec/run.json` names a different run, or when the run's handoff record names another target and this target has no pointer to the run.

#### Scenario: A missing target is refused
- **WHEN** `ds2 handoff export <run> --into ./does-not-exist` runs
- **THEN** it exits 2 with `E_HANDOFF_TARGET` and creates no directory

#### Scenario: A target linked to another run is refused
- **WHEN** a target's `.derive-spec/run.json` names run `run-A` and handoff runs from run `run-B`
- **THEN** it exits 2 with `E_HANDOFF_TARGET` naming both runs

#### Scenario: A second target is refused
- **WHEN** a run was handed off into target `A` and `ds2 handoff export <run> --into B` runs for a directory `B` with no `.derive-spec/run.json`
- **THEN** it exits 2 with `E_HANDOFF_TARGET` naming `A`, and `B` is unchanged

### Requirement: The handoff payload
`ds2 handoff export --json` SHALL print the target, the run id, the exported, kept, and unexported change ids, the written files, and the findings; it SHALL exit 0 when no finding is an error, 1 on gate failures, and 2 on refusals.

#### Scenario: A repeated handoff is a clean no-op
- **WHEN** handoff runs a second time with nothing new to export
- **THEN** the payload lists no exported change, lists every earlier change as kept, and the command exits 0
