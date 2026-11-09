# Tasks

## 1. Legacy-port schema version 2 (D1, D2, D3, D4, D14)

- [x] 1.1 Bump `schema.yaml` to `version: 2`, add the `test-plan` artifact (`tests/test-plan.md`, requires `specs`, `parity`) and the `verify` artifact (`tests/verify.md`, requires `tasks`, `test-plan`), set `apply.requires: [tasks, parity, test-plan]`; verify `openspec schema validate legacy-port` passes in a scratch target (`-m openspec`).
- [x] 1.2 Write `templates/test-plan.md` (banner, seven-column header, one example row) and `templates/verify.md` (sections for harness run, status audit, suite run, `DECISION:`); verify `test_every_named_template_is_bundled` and a new assertion on the column headers pass.
- [x] 1.3 Write the `test-plan` instruction (generated cells vs implementer cells, `red`/`green`/`n/a`, proof command, test before code) and the `verify` instruction (harness → record → `parity status --json` → full suite → `DECISION: PASS|FAIL`); verify `test_the_port_text_is_in_the_instructions` extended with the new phrases passes.
- [x] 1.4 Rewrite the apply instruction per key (read range → test red → implement → green + proof → harness → record; ticked tasks do not close, status with no missing verdict and no open row does) and add the upstream 1.16.1 scenario-step sentence to the specs instruction; update the header comment to name the re-diff point; verify the instruction tests pass and `diff` against `git -C ~/programs/openspec show v1.16.1:schemas/spec-driven/templates/*.md` shows proposal/design/tasks templates byte-identical.
- [x] 1.5 Extend `templates/acceptance.md` with optional `Anchor:` and `Also cited:` lines; verify `test_prepare_writes_the_template_entry_shape` is updated to accept the optional labels and passes.
- [x] 1.6 Green gate: `uv run pytest -q tests/test_legacy_port_schema.py` and `uv run pytest -m openspec -q -k schema`.

## 2. Ledger model and parser (D4, D5, D6)

- [x] 2.1 Add `parity/ledger.py`: `Row` (key, requirement, scenario, test_file, test_name, state, proof, orphaned, line), `parse_ledger(text) -> list[Row]` accepting escaped pipes and the trailing orphan comment, raising `LedgerError(line, reason)` for a wrong header, column count, state outside `red|green|n/a`, or a non-key Key; verify unit tests cover each error and a round trip.
- [x] 2.2 Add `render_ledger(banner, rows)` producing the exact table shape and `Row.proven` (`green`/`n/a` with non-empty proof); verify `parse(render(rows)) == rows` and the proven rule in tests.
- [x] 2.3 Register `W_TESTPLAN_OPEN`, `W_TESTPLAN_ORPHAN`, `E_TESTPLAN` in `findings.py:CODES`; verify the registry test passes.
- [x] 2.4 Green gate: `uv run pytest -q tests/test_parity_ledger.py && uv run ruff check`.

## 3. Scenario listing from specs (D7)

- [x] 3.1 Extend `reconcile.Requirement` with `scenarios: tuple[str, ...]` filled by `read_requirements` from `#### Scenario:` headings inside the block (fence-aware, whitespace-collapsed), leaving `text`, `keys` and the hash untouched; verify existing reconcile tests pass unchanged and new tests list scenarios for single- and multi-key requirements.
- [x] 3.2 Add `ledger.generated_rows(change_dir) -> list[Row]` reading `specs/**/*.md`, one row per key per scenario, one empty-scenario row for a keyed requirement with none; verify tests on a fixture spec.
- [x] 3.3 Add `ledger.merge(existing, generated) -> list[Row]` per D7 (keep by (key, scenario); append new red; keep filled vanished rows as orphaned; drop unfilled vanished rows); verify tests for each branch including byte-identical preservation of a filled row.
- [x] 3.4 Green gate: `uv run pytest -q tests/test_reconcile.py tests/test_parity_ledger.py`.

## 4. Prepare writes and merges the ledger (D7, D8)

- [x] 4.1 In `parity.prepare`, write `tests/test-plan.md` per prepared change via generate + merge, skipping handed-off changes; on `LedgerError` keep the file, report `E_TESTPLAN`, still write scenarios/seed/acceptance; verify tests: rows mirror scenarios, kept for handed-off, unparseable kept byte-identical.
- [x] 4.2 In `parity.prepare_target`, merge the ledger for every active port change (create when absent), never for archived or removed ones; verify tests: hand-written change gains a ledger, archived change gains nothing, filled row survives.
- [x] 4.3 Green gate: `uv run pytest -q tests/test_parity.py tests/test_parity_prepare.py`.

## 5. Status reports closure (D5, D6)

- [x] 5.1 In `parity_status`, read each change's ledger (run or target directory per `ParitySet`), compute `tests: {rows, proven, red, unproven, orphaned, keysWithoutRows}`, `closed`, and emit `W_TESTPLAN_OPEN` / `W_TESTPLAN_ORPHAN`; an unparseable ledger returns `E_TESTPLAN` (exit 2); `missing` and `next` unchanged; verify tests: parity done/tests open, both complete, no ledger (v1 target), misspelled state.
- [x] 5.2 Add `test_status_spawns_no_process` (monkeypatch `subprocess` to fail) over a ledger whose proofs name `pytest`; verify it passes.
- [x] 5.3 Green gate: `uv run pytest -q tests/test_parity.py`.

## 6. Legacy commit and citation fallback (D9)

- [x] 6.1 Add `SourceSnapshot.commit: str = ""` and `dirty: bool = False`; record them in `cli._prepare` for a new run via `git rev-parse HEAD` / `git status --porcelain` with `shutil.which("git")`, never re-recorded on resume; verify tests with a temp git repo (commit + dirty) and a plain directory.
- [x] 6.2 Add `RunPointer.legacyCommit: str = ""`, write it in `handoff._write_pointer`; verify `test_handoff` asserts the pointer field and that no other written file contains the commit alongside the paths rule.
- [x] 6.3 Extend `reconcile.unresolved_ranges(..., commit="")` with the `git show <commit>:<path>` fallback and a `resolvedAt` marker on the key result, wiring `legacyCommit` from the pointer in `resolve_pair`; include `Also cited:` ranges in the check; verify tests: moved file resolves at commit, past-EOF stays unresolved, no commit → tree only, also-cited failure → asserted.
- [x] 6.4 Green gate: `uv run pytest -q tests/test_reconcile.py tests/test_handoff.py tests/test_cli.py`.

## 7. Anchor and alsoCited through the pipeline (D10, D11)

- [x] 7.1 Add `RuleCard.anchor: str = ""` and `RefereeVerdict.correctedAnchor: str | None`; apply the correction in `extract/catalog.py` verdict folding; render `Anchor:` in `extract/render.py` via `block()`; verify catalog and render tests, and that the `### RULE-NNN:` heading contract test is unchanged.
- [x] 7.2 Ask for `anchor` in `extract_module.md` and `extract_lens.md`, show it in `referee.md`'s fenced card, add `anchor:` to `mapping.rule_card_block`; update `tests/test_prompts.py` pins (`RENDERED_BEFORE`, `PROMPTS_BEFORE`) on purpose; verify `test_prompts` passes and the stub e2e still passes.
- [x] 7.3 Extend `catalog_scenario` with `anchor` and `alsoCited`, `Entry` with `anchor`/`also_cited`, `read_entries` with the two optional lines, `_acceptance_payload` writing them when non-empty; verify the hash-unchanged tests in the parity-harness and reconciliation deltas pass.
- [x] 7.4 Green gate: `uv run pytest -q tests/test_extract*.py tests/test_prompts.py tests/test_reconcile.py tests/test_parity.py`.

## 8. Test-first drafting (D12)

- [x] 8.1 Restructure `artifact_tasks.md` to the per-key test-first order naming `tests/test-plan.md` and add the matching line to `DEFAULT_RULES["tasks"]`; update the tasks prompt pin; verify `test_prompts` and the propose stub tests pass, and a stub-drafted `tasks.md` names `tests/test-plan.md`.
- [x] 8.2 Verify a resumed run with propose done makes no drafting call (extend the existing replay test to assert `tasks.md` sha256 unchanged).
- [x] 8.3 Green gate: `uv run pytest -q tests/test_propose*.py tests/test_prompts.py`.

## 9. Harness failure lines and digests (D13)

- [x] 9.1 In `templates.harness_template`, print `@ <citation> [<anchor>]` on a failed verdict's stderr line and append ` — see <citation>` to its `reason`; verify `test_parity_harness` covers a failing scenario's line and reason for both interfaces.
- [x] 9.2 Add both new texts' sha256 to `SHIPPED_DIGESTS` (keep every old one); verify `test_every_current_template_is_registered` and the untouched-set upgrade test pass.
- [x] 9.3 Green gate: `uv run pytest -q tests/test_parity_harness.py tests/test_parity_prepare.py`.

## 10. Handoff guidance, export, and the target (D1, D3, D8)

- [x] 10.1 Extend `APPLY_GUIDANCE` (tests red before implementation, `tests/test-plan.md`) and `ARCHIVE_GUIDANCE` (no missing verdict and no open row); verify `test_handoff` asserts the new entries are appended to a v1 config and existing entries keep their text.
- [x] 10.2 Verify `export_change` copies `tests/test-plan.md` and never overwrites an existing one (test: filled target ledger keeps sha256 on re-export), and that `install_schema` upgrades an untouched v1 copy to v2 while an edited copy is kept with `W_HANDOFF_KEPT`.
- [x] 10.3 Extend `test_handoff_openspec.py::test_reconciliation_end_to_end` (`-m openspec`) to run `openspec status` on an exported change and assert `applyRequires` names `test-plan`, `verify` is ready, and `openspec schema validate legacy-port` reports v2 valid.
- [x] 10.4 Green gate: `uv run pytest -q tests/test_handoff*.py && uv run pytest -m openspec -q -k handoff`.

## 11. Docs and integration

- [x] 11.1 Update README: the legacy-port section (artifact table with `test-plan` and `verify`, the ledger, the per-key apply loop, `Anchor:`/`Also cited:`), the parity section (`parity status` fields, `W_TESTPLAN_*`, `E_TESTPLAN`, failure lines), the handoff tables (`legacyCommit`, ledger write-once), the configuration note on `DEFAULT_RULES`; verify every command shown runs as written against the stub e2e output.
- [x] 11.2 Update `docs/architecture.md` (ledger in the parity flow, commit in the snapshot) and the project CLAUDE.md module map; verify the Mermaid renders.
- [x] 11.3 Full green gate: `uv run pytest -q && uv run pytest -m openspec -q && uv run ruff check && uv run ruff format --check`, then `openspec validate --specs --strict` after the archive merge.
