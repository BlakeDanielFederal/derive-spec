# Proposal

## Why

Coverage across a whole legacy estate is currently invisible: the run report answers "what
did this run produce," but nothing answers "what of ncr-dev have we mined, confirmed, and
spec'd, and what is left" — especially as runs arrive slice by slice (`--pattern`) in
separate output dirs. The ncr-port effort proved the pattern with its port tracker: one
hand-edited input, everything else generated with do-not-edit banners, and a health lint
that flags the input's own staleness. derive-spec v2 already records every
coverage-relevant fact — shard lists, confirmed rule citations, groups, change gates — so
the coverage ladder can be *derived* across runs, never re-recorded.

Ported from the derive-spec v1 series (change 2 of the 2026-10-26/11-03 exploration), with
mechanics adapted to v2's architecture: the inventory is the vendored shard walk (not an
extractor SDK), the ladder rungs are v2's (mined/confirmed/grouped/proposed via run state
joins), and the run report and `ds2 status` keep their run-scoped jobs while the tracker
takes the estate-scoped one.

## What Changes

- New `ds2 tracker` command group (default home `./derived-specs/tracker`):
  - `tracker init <source>` — writes the tracker home from a template shipped inside the CLI,
    and seeds feature slices from the source's top-level directories. It never replaces an
    edited tracker.toml.
  - `tracker build` — deterministic rollup over discovered runs: per-item coverage ladder
    (`discovered → mined → confirmed → grouped → proposed`), grouped by the features in the
    hand-edited input. Nothing is recorded by agents; the build only reads.
  - `tracker health` — the staleness lint: unassigned items, selections and exclusions that
    no longer match, sign-offs older than the runs that touch their feature. Warnings carry
    new `W_TRACKER_*` codes and never abort a build.
- Runs are discovered, not registered: every directory under the tracker home's parent that
  contains `.derive-spec/state.json` is an included run; a new slice needs no toml edit.
- Generated views, all with do-not-edit banners and stamps (command, time, included-run
  ids): `STATUS.md`, one page per feature (`features/<id>.md`), and machine-readable
  `data/tracker.json` whose per-item key set is extensible for the queued changes
  (disposition columns arrive with change 3).
- **One hand-edited input**: `tracker.toml` — the source root, features (name, area,
  selection globs), explicit exclusions with reasons, and per-feature sign-offs. Read with
  the standard library (`tomllib`); the only file a person or agent edits in the home.
- **The inventory reuses the vendored sharding walk**: one item per source file the sharder
  would mine (`path`, `kind` from the extension, `loc`), so coverage and extraction can
  never disagree about what exists. Excluded files are recorded as excluded with their
  reason, never silently dropped.
- **Coverage joins are mechanical**: mined = the file is in a run's shard list; confirmed =
  a confirmed rule cites the file; grouped/proposed join through the rule ids recorded on
  the item. Citations naming no inventory item surface as coverage anomalies, never counts.

## Capabilities

### New Capabilities

- `extraction-tracker`: the deterministic cross-run coverage rollup — tracker.toml as the
  only hand-edited input, init/build/health commands, run discovery, the coverage ladder
  and its joins, generated views with banners and provenance, and the health lint.
- `tracker-inventory`: the item contract — the vendored walk as the single denominator,
  glob selection and exclusion, and the mechanical join rules.

### Modified Capabilities

<!-- None; the tracker only reads existing run state and writes its own home. The
     run-scoped PIPELINE_REPORT.md and `ds2 status` keep their jobs unchanged. -->

## Impact

- Stages touched: none. The tracker reads shard lists, rules_result.json, GROUPINGS.json
  and state.json from run outputs; writes only the tracker home.
- New findings: `W_TRACKER_*` health warnings; setup errors use the existing `E_CONFIG`
  convention. No existing finding code changes.
- No runner calls: the tracker is fully deterministic — zero added token cost.
- README runbook gains the tracker step; `docs/architecture.md` gains the tracker in the
  pipeline description and drops this change from the next-work list.
- Out of scope: disposition columns (change 3 lands them via the extensible per-item keys),
  parity rollups (change 4), any interactive viewer (the views are md + json), and a
  serve/UI surface.