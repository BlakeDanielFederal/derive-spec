# Design

## Context

The extract stage is a state machine over one in-memory catalog — dedupe before
verification, verdict folding, consolidation, the P0 panel, ids in renderer order — that
writes its result once, at the end. The journal records every call and its payload, but it
is a replay log: reconstructing a catalog from it would mean a second copy of the catalog's
semantics. The tracker already discovers runs by `state.json` (which, since the
resumable-stop fix, exists from a run's first second) and joins a handful of files
mechanically; its ladder and extensible per-item keys were designed for later columns. The
Flask RealWorld run made the gap concrete: half an hour of extraction, $8 of calls, and a
tracker that could only say "22 files discovered".

## Goals / Non-Goals

**Goals:**
- Progress visible while extraction runs: sightings, confirmations, panel judgements, cost
- One owner of catalog semantics (the extract stage); the tracker stays a pure reader
- The ladder extends to the port: a `verified` rung from recorded parity verdicts
- A watch loop with zero runner calls and zero new dependencies
- Everything additive; existing runs, catalogs, and trackers unchanged

**Non-Goals:**
- No live HTML or served page (markdown + JSON views; any static server can serve the home)
- No journal-derived catalogs
- No event-driven file watching
- No per-artifact progress inside propose (change gates already land per change)

## Decisions

**D1 — The extract stage checkpoints its own catalog.** After every barrier the stage
writes `analysis/rules_result.json` from the live catalog with `partial: true` and a
`progress` block. Alternative: the tracker reconstructs state from `journal.jsonl`.
Rejected — the journal's call records carry labels, not inputs, and its payloads are
pre-dedupe, pre-fold sightings; reconstruction would duplicate dedupe, verdict folding,
consolidation, and the panel rules in a second place that could drift from the first.

**D2 — Partial checkpoints carry no rule ids.** `RULE-NNN` is assigned once, at
completion, in renderer order over the final confirmed set; a checkpoint's rules have
`ruleId` null, and `BUSINESS_RULES.md` / `DATA_OBJECTS.md` are rendered only at completion.
Alternative: provisional ids per checkpoint. Rejected — the `### RULE-NNN:` heading
contract is parsed downstream, and an id that shifts between checkpoints invites a
disposition or a sign-off recorded against the wrong rule.

**D3 — Id-keyed consumers refuse partial catalogs.** `ds2 group`, `ds2 packet build`, and
`ds2 parity prepare` fail with `E_EXTRACT_PARTIAL` (exit 2, naming the phase) on a
checkpoint; `ds2 status` and `ds2 report` render it as partial with its counts. The full
`ds2 run` is unaffected — it enters group only after extract is done. Alternative: let
consumers read whatever is there. Rejected — a grouping over half a catalog is a wrong
answer that looks like a right one.

**D4 — Two new rungs, both derived.** `sighted` (a candidate rule awaiting its referee
cites the file; the file falls back to `mined` if every candidate is refuted) sits between
`mined` and `confirmed`; `verified` (every confirming rule in a gate-passed change carries
a parity verdict of `same`, `meets`, or `expected_diff`) sits after `proposed`. `failed`
verdicts never advance a file and are listed per feature. Alternative: counters beside the
ladder. Rejected — the ladder is the tracker's one vocabulary; a count beside it would be
a second one that can disagree with the first.

**D5 — A live run section with a stall check, from files alone.** Per included run,
STATUS.md shows phase, round, shards done/total, candidates, confirmed, rejected,
unverified, P0 judged/total, calls, cost, the checkpoint's updated-at, and the newest
journaled call label and time; a run whose stages are not done and whose newest checkpoint
or state write is older than the stall threshold (default 15 minutes, `--stall-minutes`)
gets `W_TRACKER_RUN_STALLED`. Alternative: process liveness through pid files. Rejected —
the tracker reads files from any machine that can see the run directory; a pid means
nothing there, and a dead process with a fresh checkpoint is indistinguishable from a slow
model either way.

**D6 — Watch by polling, write only on change.** `ds2 tracker watch` polls the signal
files of every discovered run (catalog, groupings, state, journal, disposition and parity
stores) by modification time and size every `--interval` seconds (default 5), rebuilds on
any change or newly discovered run, writes a view only when its content differs beyond the
banner stamp, prints one delta line per rebuild, and exits 0 on interrupt, with `--once`
after a single pass, or with `--until-done` when every included run's propose stage is
done. Alternative: filesystem events through a watcher library. Rejected — an extra
dependency with platform quirks, for calls that each take 10–90 s.

**D7 — Cadence, atomicity, resume neutrality.** Checkpoints are written at the existing
barrier points (extractor batch or lens round, referee batch, consolidation chunk, each P0
rule's pair, data objects) with the same atomic write every other artifact uses; call order
and call hashes are untouched, and the pipeline never reads a checkpoint back — on resume
the catalog is rebuilt from the journal and the first new checkpoint replaces the old one.
The stage status moves to `running` at the first checkpoint and to `done` at completion.

**D8 — Compatibility (repo rule).** Additive only: optional catalog fields with defaults
(every existing `rules_result.json` validates as complete), two rung keys in
`data/tracker.json` and two STATUS.md columns, one new section, one new command, two new
finding codes, and the until-now-unused `running` stage status. No migration.

## Risks / Trade-offs

- [Checkpoint write cost on large estates] → one JSON dump of at most a few hundred rules
  per barrier, i.e. per 10–90 s of runner time; negligible beside a single call.
- [A reader sees a half-written checkpoint] → atomic rename, as for every artifact.
- [A `sighted` file drops back to `mined` when its only candidate is refuted] → by design:
  a rung reports surviving state; refuted candidates stay visible in the run's rejected list.
- [Stall threshold false alarms with slow models] → `--stall-minutes` is a flag and the
  warning never gates; the live section shows the age so a reader can judge.
- [A watch loop left running in a script] → `--once` and `--until-done` bound it.

## Migration Plan

None required — additive only (D8).

## Open Questions

- Whether the LAN review page (`docs/pipeline-diagram.html`) should grow a tracker pane
  that polls `data/tracker.json` — deferred; a static server over the tracker home already
  serves the JSON, and the markdown views are the contract.
