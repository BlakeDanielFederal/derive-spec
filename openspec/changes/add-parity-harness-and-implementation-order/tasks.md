# Tasks

## 1. Parity artifacts from render

- [ ] 1.1 Generate per-package `parity/scenarios.json` one-to-one from accepted statements' scenarios (key = statement id + scenario name, WHEN as the act skeleton, THEN as `expected`), verified by a test asserting a two-statement × three-scenario package yields six keyed entries
- [ ] 1.2 Generate per-package `parity/seed.sql` from the tables the package's evidence touches with a declared reserved-id range, verified by a fixture package whose touched-tables set drives the emitted inserts
- [ ] 1.3 Add `E_SEED_TABLE_UNTOUCHED` on `parity record` when a seed names a table the evidence does not touch, verified by a test recording an out-of-bounds seed and asserting the finding and the rejection
- [ ] 1.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 2. The workspace-central harness

- [ ] 2.1 Ship the generic harness (`.derive-spec/parity/harness.py`: iterate → act via adapters → snapshot → reduce → compare → emit verdicts JSON) from an embedded template at render, verified by a test rendering a workspace and asserting the harness plus its do-not-edit banner
- [ ] 2.2 Ship the adapter stubs (form-login client, JWT client, oracle/postgres readers, align) beside the harness, verified by a template-inventory test asserting each stub lands
- [ ] 2.3 Keep per-package artifacts inside each package's own `parity/` directory, verified by a two-package render asserting nothing package-specific lands in the central harness dir
- [ ] 2.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 3. Recording verdicts

- [ ] 3.1 Implement `parity record --stdin`: validate scenario keys against the package and the vocabulary `same`/`meets`/`expected_diff`/`failed`, with `E_PARITY_*` findings for unknown keys or bad verdicts (exit 2 malformed, findings for semantic rejects), verified by tests for a good record, a foreign key, and a bad vocabulary word
- [ ] 3.2 Store verdicts as additive `parity` records on ledger entries with run id and date, verified by a ledger round-trip test asserting the record lands on its statement and old entries are unchanged
- [ ] 3.3 Add the packaged parity submission schema with errors() support (a contract with installed skills), verified by schema tests including a missing-field rejection
- [ ] 3.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 4. Checks, closure, and validation rules

- [ ] 4.1 Warn `P_PARITY_MISSING` in `proposal check` when a package's live statements lack parity results, warning-only, verified by a check run on an unparified package completing without error
- [ ] 4.2 Close scenario obligations in `handoff` on parity verdicts, verified by a handoff test where a `same` verdict retires the scenario's obligation
- [ ] 4.3 Enforce the task rule "a scenario task closes only on parity pass or expected difference" in the config wiring, verified by a validation test where a scenario task checked without a verdict fails validation
- [ ] 4.4 Keep `expected_diff` convention-locked: without a disposition-backed expectation a difference records `failed`, verified by a record test asserting the unexplained-difference path
- [ ] 4.5 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 5. Implementation order

- [ ] 5.1 Accept `depends_on` (package ids) on plans, validated at `proposal submit`, with `E_PLAN_CYCLE` on cycles and a lint report for edges naming unknown packages, verified by tests for the diamond, the cycle, and the dangling edge
- [ ] 5.2 Generate the numbered `openspec/INDEX.md` by topological sort (stable tiebreak by package id, parallel packages share a tier, do-not-edit banner, regenerated every render), verified by a render test asserting tiers, banner, and regeneration on edge change
- [ ] 5.3 Open each package's `tasks.md` with a confirm-deps-complete task naming its `depends_on` packages, verified by a render test over a dependent package
- [ ] 5.4 Implement `handoff plan --next` naming the first package whose dependencies are complete (unmet deps surfaced by name), verified by tests across complete, blocked, and empty states
- [ ] 5.5 Keep change names stable (`derive-<module>-<fp>`) across renders with added packages, verified by a re-render test asserting no rename
- [ ] 5.6 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 6. Package test skeletons

- [ ] 6.1 Write `tests/` skeletons into each package — one file per statement group, keyed to statement ids and scenarios, idiom from the tasks generator's table — verified by a Spring-fixture render asserting per-group files keyed by statement id
- [ ] 6.2 Stamp skeletons with the generated-file banner and keep closure keyed to statement ids and scenario names (not file contents), verified by a closure test over a rewritten skeleton that preserves keys
- [ ] 6.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 7. Output-root config wiring

- [ ] 7.1 Write the output root's `openspec/config.yaml` at render only when absent: harness location, run command, connection profiles as env-var references (never secrets in files), the per-package selection rule, and the task validation rule, verified by a fresh-render test
- [ ] 7.2 Append missing parity keys under the workspace lock when the config exists, verified by a test over an edited config asserting edits survive and keys merge
- [ ] 7.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 8. Skills and documentation

- [ ] 8.1 Update the handoff and proposal/draft skill texts with the parity step and the config-wiring instructions, riding the installer manifest, verified by installer tests asserting the text lands for all three tools
- [ ] 8.2 Update README's runbook (parity between render and handoff; `--next`) and `docs/architecture.md` (parity stage, order enforcement, this change removed from next-work), Mermaid strict-clean, verified by the mermaid render check
- [ ] 8.3 Update the project `CLAUDE.md` conventions for the parity commands, INDEX, and tests layout, verified against the after-commit documentation rules
- [ ] 8.4 Run `uv run pytest -q`, `uv run ruff check && uv run ruff format --check`, and `init --force` in a scratch workspace (skills changed); all green

## 9. Integration

- [ ] 9.1 Run `openspec validate add-parity-harness-and-implementation-order --strict` and confirm it passes
- [ ] 9.2 Run the full default suite plus the openspec-marker suite; all green
- [ ] 9.3 Render a pilot workspace end to end with `depends_on` set and parity artifacts present, and confirm INDEX, scenarios, seeds, tests, and config land together with no do-not-edit banner regressions