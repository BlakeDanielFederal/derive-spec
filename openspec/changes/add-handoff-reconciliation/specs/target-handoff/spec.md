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

### Requirement: Changes already in the target are adopted
When `ds2 handoff export` finds a gate-passed change of the run already present in the target — under `openspec/changes/<change-id>/` or `openspec/changes/archive/<date>-<change-id>/` — that the run's handoff record does not list, it SHALL adopt it: rewrite only the schema line of its `.openspec.yaml` to `legacy-port` (keeping every other key) and add it to the record marked adopted, with the sha256 of each of its files as found. No other file of an adopted change SHALL be written.

#### Scenario: A hand-copied port is adopted
- **WHEN** a target already holds `derive-article-comments` (active, `schema: spec-driven`) and `archive/2026-11-04-derive-article-tagging`, neither listed in the run's record, and `ds2 handoff export <run> --into <target>` runs
- **THEN** both `.openspec.yaml` files read `schema: legacy-port` with their `created` dates kept, the record lists both as adopted, the payload lists them under adopted, and every other file in both directories keeps its sha256

#### Scenario: Adoption happens once
- **WHEN** handoff runs again over the same target
- **THEN** both changes are listed as kept, not adopted, and nothing in them is written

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

### Requirement: Exported changes are write-once
A change directory that already exists in the target SHALL never be overwritten or merged; the only write into one is the schema line of a change being adopted. A repeated handoff SHALL export only change ids not yet in the target and list the rest as kept.

#### Scenario: An in-place fix survives a repeated handoff
- **WHEN** the operator edits a requirement in an exported change and handoff runs again
- **THEN** the edit is unchanged, the change is listed as kept, and the command exits 0

#### Scenario: A newly passed change is exported later
- **WHEN** a change that failed its gate at the first handoff is repaired, passes, is prepared, and handoff runs again
- **THEN** only that change is exported and the earlier exports are listed as kept

### Requirement: The handoff payload
`ds2 handoff export --json` SHALL print the target, the run id, the exported, adopted, kept, and unexported change ids, the written files, and the findings; it SHALL exit 0 when no finding is an error, 1 on gate failures, and 2 on refusals.

#### Scenario: A repeated handoff is a clean no-op
- **WHEN** handoff runs a second time with nothing new to export
- **THEN** the payload lists no exported change, lists every earlier change as kept, and the command exits 0
