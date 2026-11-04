# Tasks

## 1. Catalog checkpoints

- [x] 1.1 Add the optional `partial` flag and `progress` block (phase, round, shards done/total, candidates, confirmed, rejected, unverified, P0 judged/total, mined file list, calls, cost, updated-at) to the catalog model with defaults, verified by a round-trip test over an existing complete catalog file and a new partial one
- [x] 1.2 Write a checkpoint after each barrier in the extract stage (extractor batch or lens round, referee batch, consolidation chunk, each P0 rule's panel pair, data objects) through the atomic writer, with no rule ids and no markdown rendering until completion, and set the stage status `running` at the first checkpoint, verified by a stub-driven test that counts checkpoints and asserts `partial` flips to false only at the end with ids assigned once
- [x] 1.3 Keep call order and call hashes unchanged and never read a checkpoint back, verified by the existing replay test (a resume re-spawns nothing) plus a test that a stale checkpoint on disk does not influence a resumed run
- [x] 1.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 2. Consumers of a partial catalog

- [x] 2.1 Add `E_EXTRACT_PARTIAL` to the findings registry; `ds2 group`, `ds2 packet build`, and `ds2 parity prepare` refuse a partial catalog with it (exit 2, naming the phase, writing nothing), verified by CLI tests over a partial checkpoint fixture
- [x] 2.2 `ds2 status` and `ds2 report` render a partial catalog as partial with its phase and counts, verified by tests over the same fixture
- [x] 2.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 3. Tracker joins and the ladder

- [x] 3.1 Extend the ladder with `sighted` (between mined and confirmed) and `verified` (after proposed); join mined from the checkpoint's mined list as well as the shard list, sighted through pending candidates' citations, verified through recorded parity verdicts; a partial catalog contributes file-level rungs and no rule ids, verified by rollup tests for each new rung, the sighted-then-refuted fall-back, a failed verdict that does not advance, and a partial catalog that records no ids
- [x] 3.2 Extend STATUS.md, the feature pages, and `data/tracker.json` with the two rungs and a per-feature parity-failures list, verified by view tests and the rebuild-differs-only-in-stamp test
- [x] 3.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 4. Live run section and the stall lint

- [x] 4.1 Add the per-run live section to STATUS.md and per-run progress to `data/tracker.json` (phase, round, shards done/total, candidates, confirmed, rejected, unverified, P0 judged/total, calls, cost, checkpoint time, newest journaled call label and time), verified by a view test over a partial-run fixture with a journal
- [x] 4.2 Add `W_TRACKER_RUN_STALLED` (stages not done and newest checkpoint or state write older than `--stall-minutes`, default 15) to the health lint, never gating `build`, verified by tests with a stale and a fresh checkpoint
- [x] 4.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 5. Watch

- [x] 5.1 Implement `ds2 tracker watch --home --interval --stall-minutes --once --until-done --json`: poll each discovered run's signal files (catalog, groupings, state, journal, disposition and parity stores) by modification time and size, rebuild on any change or newly discovered run, write a view only when its content differs beyond the banner stamp, print one delta line per rebuild, exit 0 on interrupt, verified by a test driving `--once` across a simulated checkpoint change and asserting unchanged views are not rewritten
- [x] 5.2 Implement `--until-done` (exit 0 after a final rebuild once every included run's propose stage is done), verified by a test over a finished-run fixture
- [x] 5.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 6. Documentation

- [x] 6.1 Add the live tracking runbook to README (`ds2 run … &` beside `ds2 tracker watch`, the seven-rung ladder, the partial-catalog rule for group/packet/parity), verified by following the written commands in a scratch workspace
- [x] 6.2 Update `docs/architecture.md` (checkpoint arrow in the pipeline diagram, the tracker section's ladder and watch loop) and the project `CLAUDE.md` module map, verified by the mermaid render check and the after-commit documentation rules
- [x] 6.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 7. Integration

- [x] 7.1 Run `openspec validate add-live-extraction-tracking --strict` and confirm it passes
- [x] 7.2 Run the full default suite plus `uv run pytest -m openspec`; all green
- [x] 7.3 Run `ds2 tracker watch --home derived-specs/tracker-flask-realworld` beside the resumed Flask RealWorld run and confirm the live section advances through the P0 panel, data objects, grouping, and propose, and that the ncr-dev tracker rebuilds unchanged beyond the new columns
