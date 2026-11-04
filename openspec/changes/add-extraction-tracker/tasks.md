# Tasks

## 1. Tracker model and toml

- [x] 1.1 Implement the inventory item and ladder model in `tracker/__init__.py`: item (`path`, `kind` from extension, `loc`), rung enum `discovered → mined → confirmed → grouped → proposed`, per-item covering rule ids, extensible keys; verified by unit tests over a synthetic item set
- [x] 1.2 Implement `tracker.toml` reading via `tomllib` (source root, features with selection globs, exclusions with reason, sign-offs), with `E_CONFIG` findings for an unparseable or structurally invalid file (exit 2), verified by tests incl. a syntax-error toml and a feature without a selection
- [x] 1.3 Reuse the sharder's `matcher` for selections/exclusions (glob or plain name, path-aware) and expose a helper assigning items to features; verified by tests for glob selection, plain-name selection, and the first-match-wins order
- [x] 1.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 2. Run discovery and coverage joins

- [x] 2.1 Implement run discovery: directories under the tracker home's parent containing `.derive-spec/state.json`; a run whose `system` mismatches the toml source name or whose state is unreadable is skipped with a `W_TRACKER_*` warning, verified by tests over a fixture runs tree (good, foreign-system, and corrupt runs)
- [x] 2.2 Implement the joins: mined from `extract-rules.modules.json` file lists, confirmed from `rules_result.json` citations (citation path == item path), grouped from `GROUPINGS.json` rule ids, proposed from gate-passed change rule ids in state.json; verified by a test driving one file up the ladder across two fixture runs
- [x] 2.3 Report citations naming no inventory item as coverage anomalies in the build output, verified by a fixture run citing a file outside the walk
- [x] 2.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 3. Rollup and views

- [x] 3.1 Implement the rollup: per-feature item counts per rung, per-feature rule counts, per-item records with covering rule ids; verified by a mixed-state fixture asserting all counts
- [x] 3.2 Render `STATUS.md` (per-feature ladder table with rule counts, runs section, health section), `features/<id>.md` (per-item rung and covering rules), and `data/tracker.json` (sorted items, rollups, health), each stamped with a do-not-edit banner carrying command, time, and included-run ids, verified by snapshot-style tests incl. rebuild-differs-only-in-stamp
- [x] 3.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 4. Health and CLI

- [x] 4.1 Implement the health lint: `W_TRACKER_UNASSIGNED`, `W_TRACKER_STALE_SELECTION`, `W_TRACKER_STALE_EXCLUSION`, `W_TRACKER_SIGNOFF_STALE` (sign-off older than the newest run touching its feature); warnings never abort build, `tracker health` alone exits 1 on any, verified by tests for each code
- [x] 4.2 Implement `tracker init <source>`: write the home from the embedded template, seed features from top-level source dirs, keep an edited tracker.toml and report written/kept, verified by tests for fresh init, seeding, and the already-edited case
- [x] 4.3 Wire the `ds2 tracker` command group (init/build/health with `--home`, `--json`, exit 0/1/2 conventions; default home `./derived-specs/tracker`), verified by CLI tests over a fixture estate end to end
- [x] 4.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 5. Documentation

- [x] 5.1 Add the tracker step to README's runbook (after a run lands: init once, build after each run, fix what health flags, never hand-edit generated files) and to the workspace section, verified by following the written commands in a scratch workspace
- [x] 5.2 Update `docs/architecture.md`: the tracker in the pipeline description (cross-run rollup over discovered runs), this change removed from next-work (changes 3 and 4 remain), Mermaid strict-clean, verified by the mermaid render check
- [x] 5.3 Update the project `CLAUDE.md` conventions for the tracker commands and home, verified against the after-commit documentation rules
- [x] 5.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 6. Integration

- [x] 6.1 Run `openspec validate add-extraction-tracker --strict` and confirm it passes
- [x] 6.2 Run the full default suite plus `uv run pytest -m openspec`; all green
- [x] 6.3 Run `ds2 tracker init`/`build`/`health` against the real ncr-dev run (`derived-specs/ncr-dev`) and confirm STATUS.md, the feature page, tracker.json, and health all render with the actual slice data