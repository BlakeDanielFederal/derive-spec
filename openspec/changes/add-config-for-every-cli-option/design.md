# Design

## Context

See proposal.md — Why. What shapes the approach:

- `config.py` is a pydantic `Config` with sections (`runner`, `extract`, `acts`, `sites`, `budgets`, `target`, `openspec`) plus `source` and `output_dir`. Unknown keys are ignored today (pydantic's default).
- `cli._prepare` already treats a value the file *sets* (`model_fields_set`) as "asked for", like a flag: it warns `W_CONFIG_CHANGED` when it changes a resumed run's runner, model, target or module pattern. That rule is the model for every new key.
- The workspace's `openspec/config.yaml` holds the workspace's declarations (`parity.interface`, `parity.legacyDatabase` …), written by flags with a contradiction rule. That stays the record.
- Inventory (2026-11-10): 27 commands, 7 of which take `--config`; 22 take a run directory as a positional argument.

## Goals / Non-Goals

**Goals:**
- Any invocation of any command can be reproduced from one file plus, at most, the arguments that name a single action.
- A value in the file means exactly what its flag means: same warnings, same refusals.
- Adding a flag without deciding its config key fails a test.

**Non-Goals:**
- Changing what any flag does.
- Configuring environment variables, `tracker.toml`, or the workspace's openspec config through this file.

## Decisions

### D1 — One resolution rule: flag, then file, then default

Every command resolves its settings through one helper, `settings(command, flags, cfg)`. A flag given on the command line wins; otherwise the file's value if the file sets it; otherwise the built-in default. "The file sets it" means pydantic's `model_fields_set`, so a key written with its default value still counts as asked for, which is today's rule for the runner keys. Typer options whose default is a value (`--stall-minutes 15.0`) become `None`-defaulted options, so "not given" is distinguishable.

Rejected: merging the file into typer defaults at import time — the file is found relative to the working directory or `--config`, which typer has not parsed yet.

### D2 — The key map

Keys are snake_case, grouped by the command group they configure. Existing keys are unchanged.

| Option | Commands | Key |
|---|---|---|
| `<source>` | run, extract, tracker init | `source` (exists) |
| `--output`, `<output>`, `<run>`, `<path>` | run, extract; and every command whose only positional is a run directory | `output_dir` (exists) |
| `--runner`, `--model` | run, extract, group, propose, resume, acts draft | `runner.type`, `runner.model` (exist) |
| `--target-stack`, `--target-architecture` | run | `target.stack`, `target.architecture` (exist) |
| `--pattern` | run | `extract.module_pattern` (exists) |
| `--resume` | run, extract, group, propose | `run.resume` |
| `--only` | propose | `propose.only` |
| `--interface` | parity prepare | `parity.interface` |
| `--legacy-database`, `--modern-database` | acts draft, parity prepare | `parity.legacy_database`, `parity.modern_database` |
| `--group`, `--carry-from` | packet build | `packet.group`, `packet.carry_from` |
| `--into`, `--tools` | handoff export | `handoff.into`, `handoff.tools` |
| `--change` | handoff check | `handoff.change` |
| `--file`, `--all` | sites status | `sites.file`, `sites.all` |
| `--home`, `--stall-minutes` | tracker build, health, watch (and `--home` on init) | `tracker.home`, `tracker.stall_minutes` |
| `--interval`, `--once`, `--until-done` | tracker watch | `tracker.interval`, `tracker.once`, `tracker.until_done` |
| `--json` / `--no-json` | every command | `output.json` |

`--json` becomes typer's boolean pair `--json/--no-json`, defaulting to `None`, so `--no-json` switches off a file's `output.json: true` for one call (settled 2026-11-11). It is one option with two names, so the completeness test (D8) maps both to `output.json`.

`parity.*` in this file uses snake_case like every other key; it is a different file from the workspace's `openspec/config.yaml`, whose camelCase `parity` block stays as it is (D5).

Rejected: one section per command (`propose: {only, resume}` and `group: {resume}`) — `--resume` means one thing across the stage commands, and a key per command would let them disagree.

### D3 — Every command reads the config

`ConfigOpt` is added to every command except `version`, and every command calls the same loader: `--config` when given, else `find_config(cwd)`, else defaults. Commands that never needed a config (status, report, parity record, …) now read one because of `output_dir` and `output.json`.

Rejected: reading the config only in commands that have a behavior key — then `output_dir` and `output.json` would not reach them, and the file would still not be "every setting".

### D4 — Positional run directories become optional

For commands whose only positional argument is a run directory (or a run or its handed-off target), the argument becomes optional and falls back to `output_dir`; `tracker init` falls back to `source`; `handoff export --into` to `handoff.into`. Missing both is a usage error (exit 2) naming the argument and the key. `packet set` and `sites set` keep their run directory required: required arguments follow it, and an optional positional cannot precede a required one.

Rejected: turning every run directory into an `--output` option — it breaks every documented invocation and script.

### D5 — Workspace declarations from the file act as flags

`parity.interface`, `parity.legacy_database` and `parity.modern_database` from the file feed the same `resolve_interface` / `resolve_databases` path as the flags: recorded in the workspace config when absent there, and `E_CONFIG` before any write when they contradict it. The workspace config stays the single record of what a workspace declares; this file only supplies the value a flag would.

Rejected: letting the file's value override the workspace's declaration silently — a shared `derive-spec.yaml` used across several runs would rewrite each run's declaration.

### D6 — What stays on the command line

| Argument | Why it has no key |
|---|---|
| `--force` (run, extract, group, propose) | Moves an existing run aside. In a file it would do so on every invocation. |
| `--redraft` (propose) | Deletes a drafted change. Same reason. |
| `packet set` key, disposition, `--note`; `sites set` selector, disposition, `--note` | Each names one action on one item; a file value would apply the same answer to whatever item is next. |
| `--stdin` (acts record, parity record, packet ingest) | A no-op flag; the input is always stdin. |
| `--config` | Selects the file itself. |

A key for any of them (for example `run.force`) is refused as an unknown key (D7), so a file cannot sneak one in. The list lives in code (`cli.COMMAND_LINE_ONLY`) with these reasons, and the README prints it.

Rejected: allowing `--force` with a warning — the harm happens before anyone reads the warning.

### D7 — Unknown keys are refused

Every config model sets `extra="forbid"`. A key the config does not define is `E_CONFIG` naming the file and the dotted key (for example `runer`, `run.force`), exit 2, from every command, before anything is written.

Rejected: a warning (`W_CONFIG_UNKNOWN_KEY`) — a misspelled `runner` today silently runs on the default runner and spends money; a warning in the output of a long run is easy to miss. This is the one breaking change; a file with only today's keys is unaffected.

### D8 — The completeness test

`tests/test_cli_config.py` walks `typer.main.get_command(app)`. For every command, and for every option and positional argument except `--help`, it checks that the option maps to a config key (`cli.CONFIG_KEYS[(command, option)]` resolves to a field of `Config`) or appears in `COMMAND_LINE_ONLY`. A second test checks that `derive-spec.yaml.example` holds exactly the set of keys `Config` defines and loads cleanly.

### D9 — Compatibility

- Every flag keeps its meaning and its precedence over the file.
- A config file with only today's keys keeps working. A file with an unknown key now fails with `E_CONFIG` (BREAKING).
- Commands that took a required run directory still accept it; omitting it now falls back instead of failing.
- Run state, journal keys, prompts and the workspace config format are unchanged.

## Risks / Trade-offs

- [A shared `derive-spec.yaml` above several run directories points every command at one `output_dir`] → an explicit argument still wins; the README says to keep one file per run, or to pass the run directory.
- [`output.json: true` changes what a person sees in the terminal] → it is opt-in, and `--no-json` turns it off for one call.
- [`run.resume: true` makes a fresh `ds2 run` over an existing run continue it instead of refusing] → that is the point of the key; `--force` stays command-line only, so the file can never discard a run.

## Migration Plan

1. Ship. Existing invocations behave as before.
2. A file that fails with an unknown-key `E_CONFIG` names the key; rename or remove it.

## Open Questions

None. Settled by the user on 2026-11-11:

- `--json` gains a `--no-json` form (D2). This was the one open question.
- The user confirmed three decisions as written: unknown keys are refused, not warned (D7); `--force` and `--redraft` stay command-line only (D6); and `run.resume` keeps its key (D2, Risks).
