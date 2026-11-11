# Tasks

## 1. Strict config and the new sections (D2, D7)

- [ ] 1.1 Set `extra="forbid"` on `Config` and every section model, and make `load_config` report an unknown key as `E_CONFIG` naming the file and the dotted key; verify `tests/test_config.py` for a misspelled top-level key, a misspelled nested key, `run.force`, and today's `derive-spec.yaml.example` still loading.
- [ ] 1.2 Add the sections `run` (`resume`), `propose` (`only`), `parity` (`interface`, `legacy_database`, `modern_database`), `packet` (`group`, `carry_from`), `handoff` (`into`, `tools`, `change`), `tracker` (`home`, `stall_minutes`, `interval`, `once`, `until_done`), `output` (`json`), and `sites.file` / `sites.all`, with the same validation the flags have (interface vocabulary, database names, positive intervals); verify model tests for each key's default and each invalid value.
- [ ] 1.3 Green gate: `uv run pytest -q tests/test_config.py && uv run ruff check`.

## 2. One resolution path, on every command (D1, D3, D6)

- [ ] 2.1 Add `ConfigOpt` to every command except `version`, and one loader every command calls (`--config`, else the nearest `derive-spec.yaml`, else defaults), with setup errors through `_setup_error`; verify a CLI test per command group that a malformed file exits 2 with `E_CONFIG`.
- [ ] 2.2 Add `settings(command, flags, cfg)` resolving flag over file over default (file = `model_fields_set`), and make value-defaulted options default to `None` so "not given" is visible; make `--json` the pair `--json/--no-json` (default `None`) on every command; route every command's options through `settings`; verify tests for `tracker.stall_minutes` (file, flag over file, default), `output.json` on `ds2 status` and `--no-json` overriding it, `run.resume` on `ds2 run`, and `runner.type` on a resume still warning `W_CONFIG_CHANGED`.
- [ ] 2.3 Record `COMMAND_LINE_ONLY` in `cli.py` (`--force`, `--redraft`, the `packet set` and `sites set` operands and notes, `--stdin`, `--config`) with a reason each; verify `run.force` and `propose.redraft` in a file are refused as unknown keys.
- [ ] 2.4 Green gate: `uv run pytest -q tests/test_cli.py tests/test_cli_config.py tests/test_config.py && uv run ruff check`.

## 3. Run directories and declarations from the file (D4, D5)

- [ ] 3.1 Make the run-directory argument optional on every command whose only positional is a run directory, falling back to `output_dir`; `tracker init` to `source`; `handoff export --into` to `handoff.into`; missing both is exit 2 naming the argument and the key; verify tests for `ds2 status`, `ds2 propose --resume`, `ds2 parity status` and `ds2 handoff export` with and without the key, and that an explicit argument wins.
- [ ] 3.2 Feed `parity.interface`, `parity.legacy_database` and `parity.modern_database` into `resolve_interface` / `resolve_databases` exactly as the flags; verify a declaration recorded from the file, a contradiction refused with nothing written, and a flag winning over the file.
- [ ] 3.3 Green gate: `uv run pytest -q tests/test_cli*.py tests/test_parity*.py tests/test_reset_declare.py tests/test_handoff.py tests/test_tracker*.py && uv run ruff check`.

## 4. Completeness, docs and the example file (D6, D8)

- [ ] 4.1 Add `tests/test_cli_config.py::test_every_option_is_configurable_or_command_line_only` walking `typer.main.get_command(app)`, checking each option and positional against `CONFIG_KEYS` (resolving to a `Config` field) or `COMMAND_LINE_ONLY`; verify it fails when a dummy option is added and passes otherwise.
- [ ] 4.2 Rewrite `derive-spec.yaml.example` with every key, its default and a one-line explanation, and add a test that its key set equals the keys `Config` defines and that it loads with no finding.
- [ ] 4.3 README: the configuration section lists every key by command group, the precedence rule, the run-directory fallback, declarations applied like flags, the command-line-only list with reasons, and the unknown-key refusal; verify every documented example runs against a stub run.
- [ ] 4.4 Green gate: `uv run pytest -q && uv run pytest -q -m openspec tests/test_e2e_stub.py && uv run ruff check && openspec validate add-config-for-every-cli-option --strict`.

## Workflow follow-up

- Verify, then archive and check `openspec validate --specs --strict`.
