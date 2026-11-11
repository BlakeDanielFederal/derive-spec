# Proposal

## Why

`derive-spec.yaml` covers part of the command line. The source, the output directory, the runner, extraction, acts, sites, budgets, the target and the openspec context have keys. Most options do not:

- `--interface`, `--legacy-database` and `--modern-database`;
- `--home`, `--stall-minutes` and `--interval` for the tracker;
- `--into` and `--tools` for handoff, `--carry-from` and `--group` for packets, `--only` for propose, `--file` and `--all` for sites;
- `--resume` and `--json`, and the run directory that 22 of the 27 commands take as a required positional argument.

Only 7 commands accept `--config`, so the file cannot reach the rest at all. A misspelled key such as `runer:` is silently ignored. Repeating the same eight flags on every invocation is how runs drift apart.

## What Changes

- **One file can carry every setting the command line accepts.** `derive-spec.yaml` gains a key for every option that configures behavior (the full map is in design D2). A value set in the file behaves exactly as if its flag had been given; a flag on the command line still wins (D1). `--json` gains `--no-json`, so a file's `output.json: true` can be switched off for one call.
- **Every command reads the config.** Every command except `version` takes `--config` and otherwise finds the nearest `derive-spec.yaml` at or above the working directory, as `run` does today (D3).
- **The run directory comes from the file.** A command whose only positional argument is a run directory falls back to `output_dir` when it is omitted. `packet set` and `sites set` keep it required, because more required arguments follow it. `tracker init` falls back to `source`, and `handoff export --into` to `handoff.into` (D4).
- **Workspace declarations stay where they are.** A `parity.interface`, `parity.legacy_database` or `parity.modern_database` value in the file is applied exactly as its flag would be: recorded in the workspace's `openspec/config.yaml`, and refused with `E_CONFIG` when it contradicts what the workspace declares (D5).
- **Some arguments stay on the command line by design**, each with a stated reason (D6):
  - destructive actions (`--force`, `--redraft`), which a file would repeat on every invocation;
  - the subject of a single action (`packet set <key> <disposition> --note`, `sites set <selector> <disposition> --note`);
  - piped input (`--stdin`), and `--config` itself.
- **BREAKING: unknown keys are refused.** A key the config does not define is `E_CONFIG` (exit 2) naming the key and the file, from every command (D7).
- **Completeness is tested.** A test walks the command tree and fails when an option has neither a config key nor a recorded reason to stay off the file, so a future flag cannot be added without deciding (D8).

### Out of scope

- Environment variables (`DS2_RUNNER_CMD`, the parity URL and database variables). Connection URLs carry credentials and never go in a file.
- The tracker's `tracker.toml` (features, exclusions, sign-offs): hand-edited estate data, not command-line settings.
- The workspace's `openspec/config.yaml`, which stays the record of a workspace's declarations.
- A `ds2 config` command to print the effective settings.
- Profiles or several named configurations in one file.

## Capabilities

### New Capabilities
- `cli-configuration`: how command-line settings are defined in `derive-spec.yaml`. Covers which file a command reads, precedence between flag, file and default, the key for every option, the arguments that stay on the command line and why, refusal of unknown keys, and the completeness check.

### Modified Capabilities
- `run-lifecycle`: "A malformed config is a setup error" extends to unknown keys and to every command, not only the commands that read a config today.

## Impact

- Changed: `config.py` (new sections `run`, `propose`, `parity`, `packet`, `handoff`, `tracker`, `output`; unknown keys refused), `cli.py` (`--config` on every command; optional run-directory arguments; resolution of every option through one helper), README configuration section, `derive-spec.yaml.example` (every key).
- New: `tests/test_cli_config.py`, including the completeness test over the command tree.
- **Compatibility.** Every existing flag keeps its meaning. A config file using only today's keys keeps working, apart from unknown keys, which are now refused. No run state, journal key or prompt changes.
- Depends on `add-database-reset-and-act-checks` (the database flags) and `add-drafted-acts-and-extraction-guards` (the `acts` and `sites` commands); this branch is cut from the first.
