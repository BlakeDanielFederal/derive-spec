# cli-configuration Specification

## Purpose
Lets one `derive-spec.yaml` carry every setting the ds2 command line accepts, so a run is described by a file instead of a remembered set of flags: which file a command reads, how a file value and a flag combine, which arguments stay on the command line and why, and the check that keeps the two in step.

## Requirements

### Requirement: Every command reads the config
Every ds2 command except `version` SHALL accept `--config <file>` and, without it, SHALL read the nearest `derive-spec.yaml` at or above the working directory, if there is one.

#### Scenario: A status command finds the file
- **WHEN** `ds2 parity status` runs with no argument in a directory whose `derive-spec.yaml` sets `output_dir: derived-specs/flask`
- **THEN** it reports on `derived-specs/flask`

#### Scenario: An explicit file wins over discovery
- **WHEN** `ds2 tracker build --config other.yaml` runs in a directory that also holds a `derive-spec.yaml`
- **THEN** the settings come from `other.yaml`

### Requirement: A flag wins over the file, the file over the default
For every setting, a value given on the command line SHALL win over the config file's value, and the config file's value SHALL win over the built-in default. A value set in the file SHALL behave exactly as if its flag had been given, including the warnings and refusals the flag would cause. A typed `--force` SHALL win over the file's `run.resume`, and a flag's value SHALL be checked by the same rule as its key's value.

#### Scenario: The file sets the stall threshold
- **WHEN** `derive-spec.yaml` sets `tracker.stall_minutes: 30` and `ds2 tracker build` runs with no flag
- **THEN** the stall threshold is 30 minutes

#### Scenario: The flag overrides the file
- **WHEN** the same file is read and `ds2 tracker build --stall-minutes 5` runs
- **THEN** the stall threshold is 5 minutes

#### Scenario: A file value is "asked for" like a flag
- **WHEN** a resumed run recorded runner `claude` and the file sets `runner.type: codex`
- **THEN** the run switches to `codex` and reports `W_CONFIG_CHANGED`, as `-r codex` would

#### Scenario: A typed force wins over the file's resume
- **WHEN** the file sets `run.resume: true` and `ds2 run <src> --force` runs over an existing run
- **THEN** the existing run moves aside under `.derive-spec/previous/` and a new run starts

#### Scenario: A flag gets the file's rule
- **WHEN** `ds2 tracker build --stall-minutes 0` runs
- **THEN** it exits 2 with `E_CONFIG`, as `tracker.stall_minutes: 0` in the file would

### Requirement: A relative path in the file is relative to the file
A relative path the config file gives SHALL resolve against the directory holding the file, whether the file was discovered or named by `--config`. A path given on the command line SHALL resolve against the working directory.

#### Scenario: A file found from a subdirectory
- **WHEN** `derive-spec.yaml` sets `output_dir: derived-specs/flask` and `ds2 status` runs in a subdirectory of the file's directory
- **THEN** it reports on `derived-specs/flask` beside the file

### Requirement: A deleted change is named on the command line
`ds2 propose --redraft` SHALL delete and re-draft only the change named by `--only` on the command line; a `propose.only` value in the config file SHALL NOT satisfy it.

#### Scenario: Redraft without a typed slug
- **WHEN** the file sets `propose.only: alpha` and `ds2 propose <run> --redraft` runs without `--only`
- **THEN** it exits 2 with `E_CONFIG` and deletes nothing

### Requirement: Every behavior option has a key
Every option that configures behavior SHALL have a key in the config file: for example `run.resume`, `propose.only`, `parity.interface`, `parity.legacy_database`, `parity.modern_database`, `packet.group`, `packet.carry_from`, `handoff.into`, `handoff.tools`, `handoff.change`, `sites.file`, `sites.all`, `tracker.home`, `tracker.stall_minutes`, `tracker.interval`, `tracker.once`, `tracker.until_done`, and `output.json`, beside the keys that exist today.

#### Scenario: JSON output by default
- **WHEN** `derive-spec.yaml` sets `output.json: true` and `ds2 status` runs
- **THEN** it prints the JSON payload, as `ds2 status --json` would

#### Scenario: One call without JSON
- **WHEN** the same file is read and `ds2 status --no-json` runs
- **THEN** it prints the human-readable report

#### Scenario: The tracker home from the file
- **WHEN** the file sets `tracker.home: estates/flask/tracker` and `ds2 tracker watch --once` runs
- **THEN** it builds the views under `estates/flask/tracker`

### Requirement: The run directory comes from the file
A command whose only positional argument is a run directory (or a run or its target) SHALL use `output_dir` when the argument is omitted; `tracker init` SHALL use `source`, and `handoff export` SHALL use `handoff.into` when `--into` is omitted. When neither the argument nor the key gives a value, the command SHALL exit 2 with a usage error naming both.

#### Scenario: A stage command over the configured run
- **WHEN** the file sets `output_dir: derived-specs/flask` and `ds2 propose --resume` runs with no argument
- **THEN** it proposes over `derived-specs/flask`

#### Scenario: Neither argument nor key
- **WHEN** no config sets `output_dir` and `ds2 status` runs with no argument
- **THEN** it exits 2 naming the missing argument and the `output_dir` key

### Requirement: Workspace declarations from the file are applied like flags
A `parity.interface`, `parity.legacy_database` or `parity.modern_database` value in the config file SHALL be applied by the commands that take the matching flag, exactly as the flag: recorded in the workspace's `openspec/config.yaml` when absent there, and refused with `E_CONFIG` before anything is written when it contradicts the workspace's declaration.

#### Scenario: The file declares the legacy database
- **WHEN** the file sets `parity.legacy_database: conduit_legacy` and `ds2 acts draft` runs over a workspace that declares none
- **THEN** the workspace config gains `parity.legacyDatabase: conduit_legacy`

#### Scenario: The file contradicts the workspace
- **WHEN** the workspace declares `parity.interface: state` and the file sets `parity.interface: http`
- **THEN** `ds2 parity prepare` exits 2 with `E_CONFIG` and writes nothing

### Requirement: Some arguments stay on the command line
These SHALL have no config key, and the README SHALL say why for each: `--force` and `--redraft` (destructive, and a file would repeat them on every invocation); the subject of a single action (`packet set` key, disposition and `--note`, `sites set` selector, disposition and `--note`, `packet set` and `sites set` themselves); `--stdin`; and `--config`.

#### Scenario: Force cannot be set in the file
- **WHEN** a config file holds `run: {force: true}`
- **THEN** every command that reads it exits 2 with `E_CONFIG` naming `run.force`

### Requirement: Every option is either configurable or recorded as command-line only
The test suite SHALL walk every command's options and fail when one has neither a config key nor an entry in the recorded list of command-line-only arguments, so a new option cannot be added without that decision.

#### Scenario: A new flag without a decision
- **WHEN** a command gains a `--retries` option with no config key and no entry in the command-line-only list
- **THEN** the completeness test fails naming the command and `--retries`

### Requirement: The example file lists every key
`derive-spec.yaml.example` SHALL hold every config key with its default and a one-line explanation, and SHALL load without error.

#### Scenario: The example is complete
- **WHEN** the test suite compares the keys of `derive-spec.yaml.example` with the keys the config defines
- **THEN** they are the same set, and the file loads with no finding
