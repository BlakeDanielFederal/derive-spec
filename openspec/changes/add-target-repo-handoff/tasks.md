# Tasks

## 1. Findings, the openspec driver, and `--stdin`

- [ ] 1.1 Register `E_HANDOFF_TARGET`, `E_HANDOFF_UNPREPARED`, `E_HANDOFF_FROZEN`, `E_OPENSPEC_VERSION`, `W_HANDOFF_UNEXPORTED`, and `W_HANDOFF_KEPT` in the findings registry, verified by the registry test that every code the package emits is registered
- [ ] 1.2 Extend the openspec driver with init taking tools and the pinned `--profile core --no-animation --no-copilot-cloud`, a version probe that parses `x.y.z` from `openspec --version`, and `schema validate <name>`, verified by fake-subprocess unit tests of each argv and of version parsing (`1.14.0` below the floor, `1.15.0` and `1.16.2` at or above it)
- [ ] 1.3 Accept `--stdin` on `ds2 parity record` and `ds2 packet ingest`, the form their specs already name, with stdin remaining the only input, verified by CLI tests that pipe the same input with and without the flag and record identical stores (D7)
- [ ] 1.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 2. The `legacy-port` schema bundle

- [ ] 2.1 Fork openspec 1.15.0's `spec-driven` schema into package data as `legacy-port` version 1: add the `parity` artifact (generates `tests/acceptance.md`, requires `specs`), set apply to require `tasks` and `parity` and track `tasks.md`, and write the port text into the instructions and templates — evidence keys in requirement names, the edit-both rule for corrections, the `change`-disposition rule for deviations, the `spec-driven` redirect for work with no legacy counterpart, and the apply loop (read cited ranges, harness command, `ds2 parity record --stdin .`, `ds2 parity status .`); verified by a unit test that loads the bundled `schema.yaml` and asserts the graph edges and each required phrase (D3, D4, D5)
- [ ] 2.2 Make the acceptance template's entry shape (`## <KEY> — <name>` with `Given:`, `When:`, `Then:`, `Edge cases:`, `Citation:`) match what `parity prepare` writes, verified by a test that checks a prepare-generated `tests/acceptance.md` against the template's heading and line labels
- [ ] 2.3 Add an `openspec`-marked test that installs the bundle into a temporary project, runs `openspec schema validate legacy-port` (valid), pins a change to `legacy-port`, and asserts `openspec status --json` lists five artifacts with `applyRequires` naming `tasks` and `parity`
- [ ] 2.4 Run `uv run pytest -q`, `uv run pytest -m openspec -q`, and `uv run ruff check && uv run ruff format --check`; all green

## 3. Readiness, target, and version refusals

- [ ] 3.1 Implement handoff run loading: a partial catalog refuses with `E_EXTRACT_PARTIAL`; no gate-passed change, or a gate-passed change missing `tests/acceptance.md` or `parity/scenarios.json`, refuses with `E_HANDOFF_UNPREPARED` naming `ds2 parity prepare <run>`; all exit 2, verified by stub tests over partial and unprepared fixtures that assert the target tree is unchanged
- [ ] 3.2 Implement target checks: a missing or non-directory target, the run directory itself, a target inside the run or containing it, and a pointer with a different run id each refuse with `E_HANDOFF_TARGET`; a pointer with the same run id at a moved run path is refreshed, verified by one test per case (D7)
- [ ] 3.3 Refuse a missing CLI with `E_OPENSPEC_MISSING` and a version below 1.15.0 with `E_OPENSPEC_VERSION` naming both versions, writing nothing, verified by tests with a faked version probe (D10)
- [ ] 3.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 4. Target setup: init, config, schema

- [ ] 4.1 Run init only when the target has no `openspec/`, with `--tools` defaulting from the run's runner type (`claude`→`claude`, `codex`→`codex`, `gemini`→`gemini`, `copilot`→`github-copilot`, `custom`→`none`) and overridden by `--tools`, verified by fake-subprocess tests asserting the init argv per runner type and no init call when `openspec/` exists (D6)
- [ ] 4.2 Write the target config additively: `schema: spec-driven`, the port `context` (system, run id, target stack or "open", `openspec/target-architecture.md` when exported, the `RULE-NNN` / `<change-id>/h<N>` key convention, `.derive-spec/run.json` as the legacy-root record, the closure rule), and the `operations.apply.guidance` / `operations.archive.guidance` entries, each only where absent, appended so init's comments survive, guidance deduplicated, edited keys kept with `W_HANDOFF_KEPT`, and no `rules:` entry, verified by tests over an init-default config, an operator-edited config, and a double handoff (D12)
- [ ] 4.3 Install the schema under `openspec/schemas/legacy-port/`: write when absent, replace when every target file's sha256 matches the last export, keep an edited copy with `W_HANDOFF_KEPT`, verified by tests for all three states (D9)
- [ ] 4.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 5. Exports, the link, and the record

- [ ] 5.1 Copy every gate-passed change whole into `<target>/openspec/changes/<change-id>/`, pin the copy's `.openspec.yaml` to `schema: legacy-port` keeping `created`, re-stamp the copy's acceptance banner (`ds2 handoff`, run id, correct-only-what-legacy-does), never overwrite an existing target change directory (listed as kept), and name each gate-failed change in `W_HANDOFF_UNEXPORTED`, verified by tests that the run copies keep their sha256, an in-place target edit survives a repeated handoff, and a later-passing change is exported alone (D1, D2)
- [ ] 5.2 Export `openspec/INDEX.md` (replaced only when unedited since the last handoff, else `W_HANDOFF_KEPT`), the run's target architecture to `openspec/target-architecture.md` when absent, and the harness and adapters to `<target>/.derive-spec/parity/` write-once, verified by tests including a filled-in adapter that survives a repeated handoff (D8, D9)
- [ ] 5.3 Write `<run>/.derive-spec/handoff.json` (target, run id, exported ids, schema name and version, openspec version, tools, time, a sha256 per exported file; extended, never truncated, on repeat) and `<target>/.derive-spec/run.json` (run path, run id, legacy source root) with a deduplicated `.gitignore` entry, verified by tests including a scan that no other file handoff wrote contains the run path or the legacy root (D7)
- [ ] 5.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 6. The freeze and target-aware parity commands

- [ ] 6.1 Make `ds2 parity prepare` skip change directories listed in `handoff.json` (listed as kept, sha256 unchanged) while still writing the others and the run's `INDEX.md`, verified by a test over a run with one exported and one unexported change (D9)
- [ ] 6.2 Refuse `--force` on `ds2 run`, `ds2 extract`, `ds2 group`, and `ds2 propose` over a run that has `handoff.json` with `E_HANDOFF_FROZEN` (exit 2, naming a new output directory as the way to re-derive, nothing discarded), with `--resume` unchanged, verified by CLI tests for each command and a resume test (D9)
- [ ] 6.3 Resolve `ds2 parity status <target>` and `ds2 parity record <target>` through `.derive-spec/run.json` to the linked run (identical payloads; verdicts land in the run, nothing in the target), with a pointer to a directory lacking run state reported as `E_CONFIG` (exit 2), verified by CLI tests (D7)
- [ ] 6.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 7. The command, its gate, and the end-to-end

- [ ] 7.1 Add `ds2 handoff <run> --into <target> [--tools <ids>] [--json]`: after writing, run `openspec schema validate legacy-port` and `openspec validate <change> --strict` in the target for this invocation's exports, with each failure an `E_GATE_FAILED` finding (files kept, exit 1); print target, run id, exported/kept/unexported ids, written files, and findings; exit 0/1/2, verified by CLI tests including a second handoff that is a clean no-op exiting 0 (D11)
- [ ] 7.2 Add an `openspec`-marked end-to-end that runs the stub pipeline over `tests/fixtures/tiny-cobol`, prepares parity, hands off into a temporary target with `--tools claude`, and asserts `.claude/skills/openspec-apply-change/SKILL.md` exists, `openspec status --change <exported> --json` reports `legacy-port` with five artifacts done, `openspec instructions apply --change <exported> --json` names the harness command and `ds2 parity record --stdin .`, `openspec new change add-ci-pipeline` followed by `openspec instructions proposal --change add-ci-pipeline --json` returns `spec-driven` with no port rule, and a second handoff exports nothing
- [ ] 7.3 Run `uv run pytest -q`, `uv run pytest -m openspec -q`, `uv run ruff check && uv run ruff format --check`, and `openspec validate add-target-repo-handoff --strict`; all green

## 8. Docs

- [ ] 8.1 Add the handoff flow (run → target copy, the link, the freeze, the two schemas) as a Mermaid diagram to `docs/architecture.md` and document `ds2 handoff` in the CLI section of the README, verified by rendering the diagram without errors and by `uv run ds2 handoff --help` matching the documented options
- [ ] 8.2 Run `openspec validate add-target-repo-handoff --strict`; green
