# Proposal

## Why

Coverage across a whole legacy repo is currently tracked in hand-written prose (the pilot's
`reports/*.md` status reports) — an agent-authored artifact from scratch every time, different
from project to project, and stale the moment work continues. The ncr-port effort proved the
right pattern with its port tracker: one hand-edited input, everything else generated with
do-not-edit banners, and a health lint that flags the input's own staleness. And derive-spec
already records every coverage-relevant transition in `.derive-spec/` state (assignments,
bundles, ledger verdicts, review marks, proposal checks) — the coverage ladder can be *derived*,
never re-recorded.

This is change 2 of the queued series (after `add-project-setup-and-output-dir`; before
disposition packets and the parity harness, which add columns to what this change builds).

## What Changes

- New `derive-spec tracker` command group:
  - `tracker init` — writes the tracker home from a template shipped inside the CLI (versioned
    with the tool), and seeds its feature list from the architecture map. It never replaces an
    edited input file.
  - `tracker build` — deterministic rollup over workspace state: the coverage ladder per
    inventory item (`unassigned -> assigned -> bundled -> drafted -> judged -> reviewed ->
    proposed`), grouped by the features in the hand-edited input. Nothing is recorded by
    agents; the build only reads.
  - `tracker health` — the mapping-health lint: unassigned items, feature entries and
    exclusions that no longer resolve, and other staleness in the input. Warnings carry new
    `W_TRACKER_*` codes.
- The tracker home is a deliverable: it roots at the output resolution (change 1's
  `output_dir` family), default the workspace root — `extract-tracker/` beside `reports/`.
- Generated views, all with do-not-edit banners and source-commit pinning: a dashboard
  (`STATUS.md`), one page per feature (`features/<id>.md`), and machine-readable
  `data/tracker.json` whose column set is extensible for the queued changes (disposition and
  parity columns arrive with changes 3 and 4).
- **One hand-edited input**: `tracker.toml` — features (name, area, item selection), explicit
  exclusions with reasons, and per-feature sign-offs. Read with the standard library; the only
  file a person or agent edits in the tracker home.
- **Inventory-extractor SDK**: a fixed item contract (`id`, `kind`, `file`, `line`, `name`,
  `feature-hint` — packaged JSON schema). Entry points (http, scheduled, batch, event, db
  unit — the index's kinds) are built in; projects plug in extractors for other rule homes
  (PL/SQL routines, Kettle jobs, Drools rules) so the coverage denominator is not just
  endpoints.
- Coverage joins: entry-point items resolve via bundle provenance (ledger bundle records carry
  the entry id; statements carry `bundle_id`); every other item joins by cited-range overlap —
  an accepted statement whose evidence file and line range intersect the item counts as
  coverage. Judged = suggested, reviewed = confirmed (the port tracker's trust distinction).
- The analyze skill's text gains the tracker loop (build after assignment changes; fix what
  health flags); installed skills update via the installer manifest.

## Capabilities

### New Capabilities

- `extraction-tracker`: the deterministic coverage rollup — tracker.toml as the only
  hand-edited input, init/build/health commands, the coverage ladder and its joins, generated
  views with banners and provenance, and the health lint.
- `inventory-extractors`: the fixed item contract and the extractor seam — built-in
  entry-point extraction from the index, project extractor discovery, and item validation.

### Modified Capabilities

<!-- None; the tracker only reads existing state and writes its own home. -->

## Impact

- Stages touched: reads assignment, context (bundle records), judge, review, and proposal
  state; writes only the tracker home. No changes to graph, assign, context, submit, judge,
  referee, review, handoff logic, and no statement, bundle or ledger format changes.
- New packaged JSON schema (the inventory-item contract) — a contract with installed skills,
  so it lands with a compatibility note; the installer manifest regenerates on the next
  `init --force` in consumer repos.
- New findings: `W_TRACKER_*` health warnings; item-contract violations surface as tracker
  findings, not crashes. No existing finding code changes.
- Skills: `derive-spec-analyze` text updated (tracker loop); no new skill installed.
- README runbook gains the tracker step; `docs/architecture.md` gains the tracker in the
  pipeline description and drops this change from the next-work list.
- Out of scope: disposition packets (change 3 — its "calls needed / decided" columns land on
  the tracker views then), parity columns and the "next implementable package" rollup
  (change 4, once `depends_on` exists), any interactive viewer (the views are md + json, fit
  for the existing status skill and a future viewer), and the setup-skill two-repo reframe.