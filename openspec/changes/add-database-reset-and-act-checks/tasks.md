# Tasks

## 1. Draft-time checks on references (D8, D9)

- [ ] 1.1 In `acts/checks.py::check_act`, walk the steps in order with `known = set(params)`: collect `{{name}}` from the path, header values and every string in `json`/`body`, reject a name not yet known (naming the step and the name), then add the step's captures; verify `tests/test_acts_model.py` cases for an uncaptured token, a capture used before its step, a parameter, a reference nested in a JSON list, and a header reference.
- [ ] 1.2 Reject any expected value containing `{{` at any depth, in the act or a case, naming the expectation's location; verify tests for a top-level value, a nested list value, a case's expectation, and a plain string containing `{` that is kept.
- [ ] 1.3 Verify with `StubRunner` in `tests/test_acts_draft.py` that a reply with one bad act stores the others, and that re-running `ds2 acts draft` over a journal recorded before the checks drops the bad act with `W_ACT_REJECTED` and spends no act-drafting call.
- [ ] 1.4 Green gate: `uv run pytest -q tests/test_acts_model.py tests/test_acts_draft.py && uv run ruff check`.

## 2. The read adapter under `--legacy-only` (D1)

- [ ] 2.1 In the harness template, load `read_db.py` lazily under `--legacy-only`: when no drafted act being run has an expectation at `state…` (act or case), an absent file or a `read()` raising `NotImplementedError` yields `{}`; otherwise keep the setup error, naming the first key that reads state; parity mode unchanged; verify in `tests/test_acts_harness.py` the three scenarios of the `legacy-evidence` delta.
- [ ] 2.2 Register the new harness digests (state and http) in `SHIPPED_DIGESTS` without removing any; delete `parity/__pycache__/templates.*.pyc` after scripted edits; verify `test_every_current_template_is_registered`.
- [ ] 2.3 Green gate: `uv run pytest -q tests/test_parity_harness.py tests/test_acts_harness.py tests/test_parity_prepare.py && uv run ruff check`.

## 3. Drafting the reset's tables (D2, D3)

- [ ] 3.1 Add `models/reset.py` (`ResetTables {tables, notes}` with `tables` required; `ResetFile {runId, engine, tables, dropped: [{name, reason}]}`) and `reset_path`/`load_reset`/`write_reset`; verify model tests including a `{}` reply failing for `tables`.
- [ ] 3.2 Add `prompts/draft_reset.md` (embeds `untrusted.md`; data objects fenced as `CATALOG`; asks for physical table names including association tables, read from the models) and its pin in `RENDERED_BEFORE`; verify no existing pin moved.
- [ ] 3.3 Add `acts/reset.py`: `reset_call(catalog, source, cfg)` (template `draft_reset`, phase `acts`, label `acts:reset`, read-only, inputs `{"dataObjects": names, "engine": "postgresql"}`) and `check_tables(names, mined_files, root)` (identifier rule with an optional schema prefix, whole-word occurrence in a mined file, case-sensitive dedupe); register `W_RESET_TABLE_DROPPED`, `W_RESET_MISSING`, `W_RESET_UNDECLARED`; verify tests for an invented name, an injection-shaped name, a schema-qualified name, an association table found as a string literal, and duplicates.
- [ ] 3.4 Call it from `run_draft` after the act batches, under the same budget and outage handling, writing `analysis/reset.json`; record its counts in `state.acts.counts` (`tables`, `tablesDropped`); verify that 13 rules take 3 act calls plus 1 reset call, a second draft replays both, an outage on the reset call exits 2 with the acts written, and an exhausted reset call gives `W_RESET_MISSING`.
- [ ] 3.5 Green gate: `uv run pytest -q tests/test_acts_*.py tests/test_prompts.py && uv run ruff check`.

## 4. Declaring each side's database (D4)

- [ ] 4.1 Read `parity.legacyDatabase` / `parity.modernDatabase` from the workspace config (`recorded_databases(workspace)`), validating each as a plain database name (else `E_CONFIG`); verify tests for absent, valid and invalid values.
- [ ] 4.2 Add `--legacy-database` / `--modern-database` to `ds2 acts draft` and `ds2 parity prepare`, written with the text-insert path together with `legacyDb: DS2_PARITY_LEGACY_DB` / `modernDb: DS2_PARITY_MODERN_DB`; a flag contradicting a declared value is `E_CONFIG` exit 2 before any call or write; verify CLI tests for recording, comment survival, contradiction, and that no URL or credential is ever written.
- [ ] 4.3 Green gate: `uv run pytest -q tests/test_acts_*.py tests/test_parity_prepare.py tests/test_cli.py && uv run ruff check`.

## 5. The generated PostgreSQL adapter (D5, D6, D7)

- [ ] 5.1 Add `reset_adapter(tables, databases)` to `parity/templates.py`: a stdlib-only `align.py` that reads the side's variable, compares the URL's database name with the declared one, runs `psql <url> -v ON_ERROR_STOP=1 -q` with `SET lock_timeout = '10s'; TRUNCATE TABLE … RESTART IDENTITY CASCADE;`, then applies `seed.sql` per D6; every error names variables and database names and never the URL; verify with a fake `psql` script first on `PATH` in `tests/test_reset_adapter.py`: the argv and SQL sent, an unset variable, a mismatched database, an undeclared side, `psql` missing, a failing `psql`, the skeleton seed skipped, a filled seed applied, and no URL in any message.
- [ ] 5.2 Add `install_reset(home, reset, declared)` and `.derive-spec/parity/generated.json`: write `align.py` when absent, a shipped stub, or matching the recorded digest; keep it otherwise; teach `edited_harness_files` that a recorded generated file is untouched; call it from `run_draft`, `prepare` and `prepare_target`; warn `W_RESET_UNDECLARED` when tables exist but no database is declared; verify the three scenarios of "A generated adapter is replaced only while untouched", a hand-written `align.py` never touched, and a target generating from the run's `reset.json` and its own declaration.
- [ ] 5.3 Run the generated adapter through the real harness in `tests/test_acts_harness.py` (fake `psql` recording calls): one reset per run of every act, including cases, and exit 2 with no evidence on a database mismatch.
- [ ] 5.4 Green gate: `uv run pytest -q tests/test_reset_adapter.py tests/test_acts_*.py tests/test_parity*.py tests/test_handoff*.py && uv run ruff check`.

## 6. Docs and integration

- [ ] 6.1 README: the read adapter rule under `--legacy-only`, the reset table call and its checks, declaring a database (`--legacy-database`, `DS2_PARITY_LEGACY_DB`), the generated adapter and its guard, the two new draft-time rejections; `derive-spec.yaml.example` and the config section unchanged except where a key is documented; verify every documented command against a stub run.
- [ ] 6.2 `docs/architecture.md`: extend the acts-and-evidence diagram with `analysis/reset.json` and the generated `align.py`, and add the roadmap node; render-check the Mermaid.
- [ ] 6.3 Green gate: `uv run pytest -q && uv run pytest -q -m openspec tests/test_acts_e2e.py && uv run ruff check && openspec validate add-database-reset-and-act-checks --strict`.

## Workflow follow-up

- Live check on run 4 against the rig (legacy on :15000, database on :5433): `ds2 acts draft <run> --legacy-database conduit_legacy` (one reset call, every act call replayed; RULE-007 and RULE-052 should be dropped), set `DS2_PARITY_LEGACY_DB`, move the hand-written `align.py` aside, run the legacy-only check, and compare with the 42-holds result. Costs one call; ask before running.
- Verify, then archive and check `openspec validate --specs --strict`.
