# Tasks

## 1. Inventory item contract and built-in extraction

- [ ] 1.1 Add the inventory-item JSON schema (`id`, `kind`, `file`, `line`, `name`, `feature-hint`) to the packaged schemas with errors() support, verified by schema tests incl. a missing-field rejection
- [ ] 1.2 Implement the extractor seam (`extractors.py`): built-in entry-point extraction from the index (all indexed kinds, `kind:file:line:name` ids) plus discovery of `.derive-spec/extractors/*.py` modules exposing `extract(source_root)`, verified by tests over the shop fixture index plus a temp extractor module
- [ ] 1.3 Make malformed items and raising extractors tracker findings (extractor name + field/reason) that skip the item without aborting, verified by tests feeding a broken extractor and an invalid item
- [ ] 1.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 2. tracker.toml and init

- [ ] 2.1 Implement tracker.toml reading via `tomllib` (features: name, area, selection by package/file-glob/kind; exclusions with reason; sign-offs), with a W_TRACKER finding for an unparseable file (exit 2), verified by tests incl. a syntax-error file
- [ ] 2.2 Implement `tracker init`: write `<output root>/extract-tracker/` from the embedded template (STATUS.md skeleton, features/ dir, data/ dir) and seed tracker.toml's features from the architecture map (module=area, fp=feature), keeping an existing toml and reporting written/kept, verified by tests for fresh init, archmap seeding and the already-edited case
- [ ] 2.3 Seed from entry-point kinds when no architecture map exists (bootstrap workspace), verified by a test with index but no map
- [ ] 2.4 Verify the home follows `resolve_output` (docs/extract-tracker/ when configured, workspace root when unset; nothing lands under .derive-spec/), covered by tests in both states
- [ ] 2.5 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 3. Coverage rollup

- [ ] 3.1 Implement the ladder computation: unassigned -> assigned -> bundled -> drafted -> judged -> reviewed -> proposed, reading assignments, ledger bundle records (entry.id join), statements (bundle_id join), judge verdicts, review marks and a read-only `proposal check` per plan, verified by tests driving a package through the ladder state by state
- [ ] 3.2 Implement citation-overlap coverage for non-endpoint items (evidence file+range intersection), verified by a test where a PL/SQL-style item is covered only by a citing statement
- [ ] 3.3 Compute per-feature rollups with suggested (judged-only) and confirmed (accepted) counts shown side by side, plus package-level handoff/ratification reported but not counted, verified by a mixed-state test asserting both counts
- [ ] 3.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 4. Views, health and provenance

- [ ] 4.1 Render STATUS.md (per-feature table with ladder counts, suggested/confirmed, health section), features/<id>.md (per-item state and covering statement) and data/tracker.json (sorted flat items + rollups, extensible per-item keys), all with do-not-edit banners stamped with source commit, command and time, verified by snapshot-style tests incl. rebuild-differs-only-in-stamp
- [ ] 4.2 Implement the health lint: W_TRACKER_UNASSIGNED_FEATURE (item in no feature), W_TRACKER_STALE_SELECTION (selection matches nothing), W_TRACKER_STALE_EXCLUSION, W_TRACKER_SIGNOFF_STALE (sign-off on changed coverage); warnings never abort build; `tracker health` runs alone and exits 1 on any, verified by tests for each code
- [ ] 4.3 Wire the `tracker` CLI group (init/build/health with --json, --root, exit 0/1/2 conventions), verified by CLI tests over the fixture workspace end to end
- [ ] 4.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 5. Skills and documentation

- [ ] 5.1 Update the `derive-spec-analyze` skill text with the tracker loop (init once, build after assignment/state changes, fix what health flags, never hand-edit generated files), verified by installer tests asserting the text lands for all three tools
- [ ] 5.2 Add the tracker step to README's runbook (after assignment: init, build, health) and to the workspace section (the home beside reports/), verified by following the written commands in a scratch workspace
- [ ] 5.3 Update `docs/architecture.md`: tracker in the pipeline description, the two-repo canonical layout note, this change removed from next-work (changes 3 and 4 remain), Mermaid strict-clean, verified by the mermaid render check
- [ ] 5.4 Update the project `CLAUDE.md` conventions/layout for the tracker commands and home, verified against the after-commit documentation rules
- [ ] 5.5 Run `uv run pytest -q`, `uv run ruff check && uv run ruff format --check`, and `derive-spec init --tools claude --force` in a scratch workspace (skill changed); all green

## 6. Integration

- [ ] 6.1 Run `openspec validate add-extraction-tracker --strict` and confirm it passes
- [ ] 6.2 Run the full default suite plus `uv run pytest -m openspec`; all green