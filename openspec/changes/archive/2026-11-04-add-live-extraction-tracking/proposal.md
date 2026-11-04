# Proposal

## Why

The tracker answers "what of the estate is mined, confirmed, grouped, and proposed" —
but only after a stage finishes, because the extract stage holds its catalog in memory
and writes `rules_result.json` once, at the end. During the Flask RealWorld run (34 calls,
97 sightings, 73 referee verdicts, a P0 panel in progress, $8 spent) every
`tracker build` showed 22 files `discovered` and nothing else; the only live record was
the journal, which is a replay log, not a catalog. The tracker is meant to track the
extraction process — and, after propose, the port — so progress must be visible while it
happens: as rules are sighted, as referees confirm them, as the panel judges them, and
later as parity verdicts land.

## What Changes

- **Extraction checkpoints** (new capability `extraction-checkpoints`): the extract stage
  writes its catalog after every barrier (an extractor batch or lens round, a referee
  batch, a consolidation chunk, each P0 rule's panel pair, the data-objects call) as
  `analysis/rules_result.json` with `partial: true` and a `progress` block (phase, round,
  shards done/total, candidates, confirmed, rejected, unverified, P0 judged/total, the
  mined file list, calls, cost, updated-at). Partial checkpoints carry no `RULE-NNN` ids —
  ids are assigned once, at completion, in renderer order — and `BUSINESS_RULES.md` is
  rendered only at completion, so the heading contract never carries an unstable id.
  `state.json` records the stage `running` from the first checkpoint. Consumers that key
  on ids — `ds2 group`, `ds2 packet build`, `ds2 parity prepare` — refuse a partial
  catalog with `E_EXTRACT_PARTIAL`; `ds2 status` and `ds2 report` render it as partial.
  Writes are atomic, so a watcher never reads a torn file. (D1, D2, D3, D7)
- **The ladder grows two rungs** (modified `extraction-tracker`, `tracker-inventory`):
  `sighted` between `mined` and `confirmed` (a candidate rule awaiting its referee cites
  the file) and `verified` after `proposed` (every confirming rule in a gate-passed change
  carries a parity verdict of `same`, `meets`, or `expected_diff`). `mined` joins the
  checkpoint's mined list as well as the shard list, so lens-mode runs climb too. A partial
  catalog contributes file-level rungs only — never rule ids. `failed` verdicts never
  advance a file and are listed per feature. (D4)
- **A live run section and a stall check** (modified `extraction-tracker`): STATUS.md
  gains, per included run, its phase, round, counts, calls, cost, last checkpoint time and
  newest journaled call; a run whose stage is not done and whose newest checkpoint or
  state write is older than the stall threshold (default 15 minutes) is flagged
  `W_TRACKER_RUN_STALLED` — a warning, never a gate. (D5)
- **`ds2 tracker watch`** (modified `extraction-tracker`): rebuilds the views whenever a
  discovered run's checkpoint, groupings, state, journal, dispositions, or parity store
  changes (polling by modification time and size, default every 5 s), writes a view only
  when its content changed beyond the banner stamp, prints one delta line per rebuild, and
  exits on interrupt or — with `--until-done` — when every included run has finished
  proposing. Zero runner calls, no new dependency. (D6)

## Capabilities

### New Capabilities

- `extraction-checkpoints`: the extract stage's live catalog contract — checkpoint cadence
  and shape, no ids until final, rendering only at completion, the `running` stage status,
  atomic writes, resume neutrality, and the `E_EXTRACT_PARTIAL` refusal in id-keyed
  consumers.

### Modified Capabilities

- `extraction-tracker`: the ladder gains `sighted` and `verified`; discovery reads the
  checkpoint's progress and the newest journaled call; STATUS.md gains the live run
  section; the health lint gains `W_TRACKER_RUN_STALLED`; the CLI surface gains `watch`
  and its loop contract.
- `tracker-inventory`: the mechanical joins gain the checkpoint's mined list, the sighted
  join through pending candidates, the verified join through parity verdicts, and the rule
  that a partial catalog contributes no rule ids.

## Impact

- Stages touched: extract (checkpoint writes at the existing barrier points — no change to
  call order, call hashes, or resume replay; the checkpoint is derived from the in-memory
  catalog and never read back by the pipeline). group, packet, and parity gain one guard
  each. The tracker gains joins, two columns, a section, a lint, and a command.
- New findings: `E_EXTRACT_PARTIAL`, `W_TRACKER_RUN_STALLED`. New optional catalog fields
  (`partial`, `progress`) with defaults — every existing `rules_result.json` validates as
  complete. `data/tracker.json` gains two rung keys and per-run progress; STATUS.md gains
  two columns and one section.
- Zero runner calls anywhere in this change; no new dependency.
- Out of scope: a served or HTML live page (the views stay markdown + JSON; any static
  server over the tracker home serves them), filesystem-event watching (polling is enough
  for calls that take 10–90 s each), reconstructing catalogs from the journal (the extract
  stage is the sole owner of catalog semantics), per-artifact progress inside propose
  (change gates already land in `state.json` per change), and parity execution itself.
