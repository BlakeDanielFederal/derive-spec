# Spec Delta

## Purpose

Governs the propose stage: which groups get drafted, when a drafted change passes its gate,
what the stage may write into the run's openspec workspace, and which disposition steering
every draft and repair receives.

## ADDED Requirements

### Requirement: Only the named group is drafted
`ds2 propose <out> --only <slug>` SHALL draft (or, with `--redraft`, redraft) only that group's change. It SHALL keep every other recorded change and the propose stage's status as they were, and SHALL refuse a slug that GROUPINGS.json does not hold with `E_CONFIG`, exit 2, writing nothing.

#### Scenario: Repairing one change of two
- **WHEN** a run has two gate-passed changes and `ds2 propose <out> --only payroll-guards --resume` runs
- **THEN** `state.json` still lists both changes, and the other change's record is unchanged

#### Scenario: A mistyped slug
- **WHEN** `ds2 propose <out> --only no-such-group --resume` runs
- **THEN** it exits 2 with `E_CONFIG` naming `no-such-group`, and `state.json` keeps its sha256

#### Scenario: Drafting one group of an unproposed run
- **WHEN** `ds2 propose <out> --only payroll-guards` runs before the propose stage is done
- **THEN** the propose stage is still not done, and `ds2 resume <out>` drafts the remaining groups

### Requirement: The gate needs every artifact
A drafted change SHALL be `gate-passed` only when every artifact its schema defines exists with non-blank content, and `openspec validate --strict` and the capability-coverage check both pass.

#### Scenario: Design skipped by the call budget
- **WHEN** the call budget runs out after a change's proposal and specs are written
- **THEN** the change is `gate-failed`, and its issues name `design` and `tasks` as missing

#### Scenario: A blank design draft
- **WHEN** every design reply for a change is `{"content": "   "}`
- **THEN** the change is `gate-failed`, and no blank `design.md` is written

### Requirement: Drafting problems are reported
An artifact skipped because a budget ran out SHALL be reported `W_BUDGET_TRUNCATED`, and an artifact with no usable draft `E_RUNNER_FAILED`. Each SHALL name the change and the artifact, and SHALL stay in the change's recorded issues after the gate runs.

#### Scenario: A budget stop surfaces
- **WHEN** a change's tasks artifact is skipped because `max_calls` was reached
- **THEN** `ds2 propose --json` prints `W_BUDGET_TRUNCATED` naming the change and `tasks`, and the change's recorded issues still name it after the gate

### Requirement: Drafting keeps the workspace config
When the propose stage writes the run's `openspec/config.yaml`, it SHALL keep every top-level key it does not own, including a `parity` block, with its value unchanged.

#### Scenario: Propose after declaring HTTP parity
- **WHEN** `ds2 parity prepare <run> --interface http` has run and `ds2 propose <run> --only payroll-guards --redraft` follows
- **THEN** `openspec/config.yaml` still holds `parity.interface: http`, and a later `ds2 parity prepare <run>` installs the HTTP harness

### Requirement: Every draft gets the same steering
Every draft and gate-repair prompt for an artifact SHALL carry the same disposition steering for that artifact: out-of-scope entries for the proposal, and intended decisions and open questions for the design.

#### Scenario: A repaired proposal keeps its out-of-scope entry
- **WHEN** RULE-004 has a recorded `skip` and the change's first proposal fails capability coverage
- **THEN** the proposal repair prompt holds RULE-004's out-of-scope entry with its recorded reason

### Requirement: A group whose rules are all skipped is not drafted
A group whose every rule has a latest `skip` disposition SHALL get no change. The propose payload and PIPELINE_REPORT.md SHALL list it as out of scope, and it SHALL NOT count as gate-failed.

#### Scenario: Every rule skipped
- **WHEN** both rules of group `legacy-printing` have a latest `skip` disposition and `ds2 propose <out>` runs
- **THEN** no `openspec/changes/derive-legacy-printing/` is created, the payload lists `legacy-printing` as out of scope, and the exit code is not raised by it
