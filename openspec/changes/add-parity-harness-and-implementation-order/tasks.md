# Tasks

## 1. Parity model and store

- [x] 1.1 Add the parity model in `models/parity.py`: records (`ruleId`, `change`, `verdict` same/meets/expected_diff/failed, `expectedNote`, `runId`, `date`, provenance), the append-only store `.derive-spec/parity.json` with latest-per-rule reads and atomic writes under the workspace lock, verified by store round-trip tests including a second verdict overriding the first
- [x] 1.2 Validate the verdict vocabulary and keys with `E_PARITY_*` findings (unknown rule id, unknown change, verdict outside the vocabulary), verified by tests for each finding
- [x] 1.3 Enforce the disposition-backed `expected_diff`: accepted only for rules with a recorded `change` disposition, carrying that note verbatim; unbacked differences rejected, verified by tests for the backed and unbacked cases
- [x] 1.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 2. Prepare: per-change skeletons

- [x] 2.1 Generate `parity/scenarios.json` per gate-passed change — one entry per rule (key = ruleId, act from WHEN, expected from THEN, Given and edge cases as context) — read from the run's catalog and change records, verified by a test asserting a three-rule change yields three keyed entries
- [x] 2.2 Generate `parity/seed.sql` from the data objects the change's rules consume (object name, source citation, fields, one declared reserved-id range), verified by a fixture whose rules consume two objects asserting only those appear
- [x] 2.3 Generate `tests/acceptance.md` per change — banner plus one section per rule (Given/When/Then, edge cases, citation, closure rule), verified by generation tests over a mixed fixture
- [x] 2.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 3. Prepare: harness, adapters, and config keys

- [x] 3.1 Ship the workspace-central harness template (`.derive-spec/parity/harness.py`: iterate scenarios → act via adapters → snapshot → reduce to seeded objects → compare → emit verdicts JSON) from an embedded template, written only when absent, verified by a double-prepare test
- [x] 3.2 Ship the adapter seams (form-login client, JWT client, DB reader, align) beside the harness, write-once so filled-in adapters are never clobbered, verified by a test that edits an adapter and re-prepares
- [x] 3.3 Append the parity keys to the workspace `openspec/config.yaml` only when absent (harness path, run command, env-referenced profiles, per-package selection rule), verified by tests over a fresh and an edited config
- [x] 3.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 4. Prepare: the implementation index

- [x] 4.1 Read authored edges from the optional hand-edited `analysis/depends.json` (slug → [slugs]); default edges make every capability change depend on the bootstrap change when one exists; unknown slugs are reported by name, verified by tests for defaults, authored chains, and dangling edges
- [x] 4.2 Detect cycles with `E_PLAN_CYCLE` (naming the cycle) and refuse to write the index, verified by a two-slug cycle test
- [x] 4.3 Write the numbered bannered `openspec/INDEX.md` (topological sort, stable tiebreak by slug, parallel changes share a tier, regenerated each prepare, names stay `derive-<slug>`), verified by tier tests and a rebuild-differs-only-in-stamp test
- [x] 4.4 Open each change's acceptance checklist with a confirm-deps section naming its INDEX number and dependencies, verified by a checklist test over a dependent change
- [x] 4.5 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 5. Record and status

- [x] 5.1 Implement `ds2 parity record --stdin`: validate keys and verdicts against the change's scenarios and the store rules, append with run id and date, exit 2 on findings, verified by CLI tests for a clean record and each rejection
- [x] 5.2 Implement `ds2 parity status`: per gate-passed change, rules with/without verdicts; `W_PARITY_MISSING` warnings and exit 1 when any; the first implementable change (first in index order whose dependencies are all gate-passed), verified by status tests across covered, uncovered, and dependency-blocked states
- [x] 5.3 Wire the `ds2 parity` command group (prepare/record/status with `--output`, `--stdin`, `--json`, exit 0/1/2 conventions), verified by CLI tests end to end over a fixture run
- [x] 5.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 6. Tracker parity columns

- [x] 6.1 Join each run's parity store onto items through the citation join; record verdicts on the items' extensible keys, verified by a rollup test where a verified rule's item carries its verdict
- [x] 6.2 Add the per-feature `parityDecided` rollup count and its STATUS.md column, verified by a mixed-state test asserting the count
- [x] 6.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 7. Documentation

- [x] 7.1 Add the parity loop to README's runbook (after propose: prepare, implement against the acceptance checklists, run the harness via the project's adapters, record verdicts, status) and to the workspace section, verified by following the written commands in a scratch workspace
- [x] 7.2 Update `docs/architecture.md`: the parity stage in the pipeline description, the series complete, Mermaid strict-clean, verified by the mermaid render check
- [x] 7.3 Update the project `CLAUDE.md` conventions for the parity commands, stores, and INDEX, verified against the after-commit documentation rules
- [x] 7.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 8. Integration

- [x] 8.1 Run `openspec validate add-parity-harness-and-implementation-order --strict` and confirm it passes
- [x] 8.2 Run the full default suite plus `uv run pytest -m openspec`; all green
- [x] 8.3 Run `ds2 parity prepare` and `ds2 parity status` against the real ncr-dev run (`derived-specs/ncr-dev`) and confirm the harness, adapters, four changes' scenarios/seeds/checklists, the bootstrap-first INDEX, and the missing-verdicts status all render with the real slice data; do NOT record verdicts — execution belongs to the project's runtime