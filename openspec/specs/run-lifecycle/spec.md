# run-lifecycle Specification

## Purpose
Governs how `ds2 run|extract|group|propose|resume|status|doctor` start, continue, and restart a
run: which recorded settings a resume keeps, what `--force` does with an earlier run's outputs,
how setup errors are reported, and how status points at the next command.

## Requirements

### Requirement: A runner switch on resume drops the recorded model
When a resumed run is given a different runner and no model, by flag or by config, the run SHALL continue with the new runner's default model instead of the recorded one. `W_CONFIG_CHANGED` SHALL name both the runner change and the model change.

#### Scenario: Switching to codex without a model
- **WHEN** a run recorded with runner `claude` and model `opus` is resumed with `ds2 run <src> --resume -r codex`
- **THEN** no codex call is given `opus`, and the command warns `W_CONFIG_CHANGED` for `runner changed: claude → codex` and for the model change

### Requirement: Target inputs given on resume apply
A `--target-stack` or `--target-architecture` given on an existing run, by flag or by config, SHALL replace the run's recorded target inputs and warn `W_CONFIG_CHANGED` naming what changed. Changes already drafted SHALL keep their drafts.

#### Scenario: Choosing the target after extraction
- **WHEN** a run stopped before propose is resumed with `ds2 run <src> --resume --target-stack go --target-architecture arch.md`
- **THEN** `state.json` records stack `go` and the text of `arch.md`, the bootstrap proposal prompt carries both, and the command warns `W_CONFIG_CHANGED`

### Requirement: Next-step hints run as printed
Every next-step command that `ds2 status` prints for a run SHALL be accepted by ds2 over that run as printed, without a refusal for an existing run.

#### Scenario: A stalled extraction
- **WHEN** a run's extract stage is not done and `ds2 status <out>` prints its next command
- **THEN** the printed command includes `--resume`, and running it continues the run instead of exiting 2 with `E_CONFIG`

#### Scenario: Grouping and drafting next
- **WHEN** extraction is done and grouping is not
- **THEN** the printed command is `ds2 group <out> --resume`

### Requirement: Force moves the earlier run aside
`ds2 run --force` and `ds2 extract --force` over an existing run that was not handed off SHALL first move everything that run generated or recorded (its state, journal, analysis directory, report, derived changes and index, and its disposition, carry, and parity stores) into `.derive-spec/previous/<old-runId>/`. The new run SHALL start with none of them. The parity adapters, the workspace config, and the operator's `analysis/topology.json` and `analysis/depends.json` SHALL stay in place.

#### Scenario: Restarting a finished run
- **WHEN** `ds2 run <src> --output <out> --force` runs over a finished run `run-20261104-053913` with two gate-passed changes and a dispositions store
- **THEN** those files are under `<out>/.derive-spec/previous/run-20261104-053913/`, and the new run drafts both changes with new propose calls

#### Scenario: Recorded answers survive
- **WHEN** a forced restart moved the earlier run's `dispositions.json` aside
- **THEN** the moved file keeps its sha256, and the new run's dispositions store is empty

### Requirement: Stage commands refuse force
`ds2 group --force` and `ds2 propose --force` SHALL exit 2 with `E_CONFIG` naming `ds2 run <src> --force` and `ds2 propose <out> --only <slug> --redraft`, and SHALL discard nothing. A handed-off run SHALL keep its `E_HANDOFF_FROZEN` refusal.

#### Scenario: Forcing the group stage
- **WHEN** `ds2 group <out> --force` runs over a run whose extract stage is done
- **THEN** it exits 2 with `E_CONFIG`, and `state.json` and `journal.jsonl` keep their sha256

### Requirement: An unknown runner is a setup error
A runner type outside `claude|copilot|codex|gemini|custom`, given by flag or by config, SHALL exit 2 with `E_CONFIG` naming the value, before any run state is written.

#### Scenario: A mistyped runner
- **WHEN** `ds2 run <src> -o out -r claud` runs with no run in `out`
- **THEN** it exits 2 with `E_CONFIG` naming `claud`, and `out/.derive-spec/state.json` does not exist

### Requirement: A malformed config is a setup error
A config file that is missing, unreadable, not valid YAML, not of the config's shape, or holding a key the config does not define SHALL exit 2 with `E_CONFIG` naming the file (and the key, for an unknown one), from every command that reads one, including `ds2 doctor`.

#### Scenario: Unclosed YAML
- **WHEN** `ds2 run <src> --config bad.yaml` runs and `bad.yaml` holds `runner: [unclosed`
- **THEN** it exits 2 with `E_CONFIG` naming `bad.yaml`, without a traceback

#### Scenario: Doctor with a missing config
- **WHEN** `ds2 doctor --config /nonexistent.yaml` runs
- **THEN** it exits 2 with `E_CONFIG`

#### Scenario: A misspelled key
- **WHEN** `ds2 status --config derive-spec.yaml` runs and the file holds `runer: {type: claude}`
- **THEN** it exits 2 with `E_CONFIG` naming `derive-spec.yaml` and `runer`

### Requirement: Setup errors are JSON under --json
Every command given `--json` SHALL print its setup errors on stdout as a JSON payload whose findings name the error, and SHALL exit 2.

#### Scenario: Status of a missing run
- **WHEN** `ds2 status ./missing --json` runs
- **THEN** stdout is a JSON object whose findings hold `E_CONFIG`, and the exit code is 2

### Requirement: Status flags merged duplicates still confirmed
`ds2 status <out>` SHALL warn `W_CATALOG_FOLDED_CONFIRMED`, naming the count and the rule ids, when the run's catalog lists a rule as both folded and confirmed. It SHALL change no file.

#### Scenario: A run extracted before the fix
- **WHEN** `ds2 status <out>` runs over a run whose catalog has 15 folded rules that are also confirmed
- **THEN** it warns `W_CATALOG_FOLDED_CONFIRMED` naming 15 rules and their ids, and every file in the run keeps its sha256

### Requirement: Resume keeps the recorded module pattern
A run SHALL record the module pattern it started with in `state.json`. A resume SHALL keep it unless a `--pattern` flag or the config's `extract.module_pattern` asks for another, which SHALL replace it with `W_CONFIG_CHANGED`. A run recorded without a pattern SHALL resume over the whole estate, as before.

#### Scenario: A sliced run resumed bare
- **WHEN** a run started with `ds2 run <src> --pattern 'payroll/*'` halts and `ds2 resume <out>` runs
- **THEN** sharding uses `payroll/*`, and no extractor call is made for a module outside it

#### Scenario: A different slice asked for
- **WHEN** that run is resumed with `ds2 run <src> --pattern 'billing/*' --resume`
- **THEN** the command warns `W_CONFIG_CHANGED` naming both patterns, and `state.json` records `billing/*`

### Requirement: A mid-panel resume warns that the panel runs again

When an extract invocation finds journaled per-rule P0 compliance calls recorded under the earlier per-rule keys, it SHALL warn `W_PANEL_REKEYED` once, stating that those results were not reusable and the panel runs again, and SHALL read no verdict from them.

#### Scenario: Resuming a run stopped mid-panel
- **WHEN** `ds2 resume <out>` continues a run whose journal holds `p0:<name>:j1` call records and no finished extract stage
- **THEN** the invocation records one `W_PANEL_REKEYED` warning, issues the batched compliance call, and the old records stay in the journal unread

#### Scenario: A fresh run
- **WHEN** a run's journal holds no per-rule compliance record
- **THEN** no `W_PANEL_REKEYED` warning is recorded
