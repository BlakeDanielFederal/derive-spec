# Design

## Context

See proposal.md (Why). The relevant current state:

- `assign_rule_ids()` numbers confirmed rules `RULE-NNN` in renderer sort order, so an id
  is stable only for one catalog. The catalog's own dedupe key is (source file, normalized
  name).
- A `RuleCard` carries `source` (`path:start-end`) and `alsoCited` (the citations of its
  other sightings, which consolidation folded in).
- Dispositions (`DispositionEntry`: ruleId, disposition, note, at, packet, provenance) and
  parity verdicts are keyed by that run-scoped id. `packet build` runs between group and
  propose, and propose reads the dispositions while it drafts.
- A run's state records `sourceSnapshot.manifestSha`: a hash of every source file's
  repo-relative path and size over the whole legacy tree. It does not depend on `--pattern`,
  and file contents are not hashed.
- The tracker joins every sibling run of an estate onto the same items. It keys
  `item.rules`, `dispositions`, `parityVerdicts`, and `keyTiers` by bare rule id, so two
  runs' `RULE-001`, which are different rules, merge today.

Measured on two extractions of the Flask RealWorld app with the same source: 96 distinct
earlier candidates and 64 confirmed rules.

| Signal | Matches |
|---|---|
| Same file and normalized name | 0 |
| Citation overlap ≥ 0.5 | 54 |
| Same file, wording overlap ≥ 0.4 | 2 |

Splits and merges were common: 25 earlier rules matched 2 or more confirmed rules, and 34
confirmed rules were matched by 2 or more earlier ones. The merge count is inflated by
pre-consolidation duplicates. At `views.py:70-75` the two runs read the code in
contradicting ways ("author-gated, no existence check" against "no existence or ownership
guard").

## Goals / Non-Goals

**Goals:**
- A decision recorded once is offered again, with its reason, wherever the same lines are
  read again.
- A carried answer is always seen next to both readings before it counts.
- Every decision either finds a home in run B or is reported as unmatched.
- Zero runner calls, and run A and its target are never written.

**Non-Goals:**
- Deciding whether two readings mean the same thing. A person decides that in the packet.
- Carrying anything into run B's target, or carrying across changed source.
- Choosing which sibling run is current in the tracker.

## Decisions

**D1 — Identity is citation overlap within one file.** Each run A rule's ranges (its
`source` plus `alsoCited`) are compared with each run B rule's ranges. A pair's score is the
best Jaccard overlap of line ranges in the same file: shared lines divided by the lines the
two ranges span together. A score of 0.5 or more is a match, and any score above 0 is
"nearby", used only to name the nearest rule in an unmatched report. The threshold is fixed
(decided 2026-11-06) and recorded in each match table, so a later tuning can tell old tables
apart.

Alternatives considered:
- Names or the dedupe key. Rejected: 0 of 96 matched.
- Wording similarity. Rejected: too weak (0.2–0.3 even for clear matches) and not
  deterministic in spirit.
- A runner judging sameness. Rejected: it costs a call per pair, and a person must still
  confirm.

**D2 — The match table is computed once and stored in run B.**
- `packet build --carry-from` writes `.derive-spec/carry.json` (a `CarryPlan`): the source
  run's path, id, and fingerprint; per run B rule, its run A keys with overlap, reading,
  answer, and judgment; and the unmatched run A answers.
- Every later `packet build`, ingest, `packet status`, and tracker build reads it. A new
  `--carry-from` replaces it, so there is one predecessor per run.

Alternative considered: recompute on every build from a remembered run A path. Rejected:
run A may move, and two builds could disagree.

**D3 — Agreement decides the pre-fill; splits fan out.**
- A run A answer reaches every run B rule it matches.
- A run B item is pre-ticked only when all its carried answers share one disposition.
- The notes region is pre-filled only when exactly one distinct note was recorded. A
  pre-ticked `change` or `skip` with differing notes therefore leaves the notes empty, and
  ingest's existing `E_PACKET_NOTE_REQUIRED` forces a fresh note.
- Disagreement leaves every box unticked and lists every carried answer.

Alternatives considered:
- One-to-one assignment (best match only). Rejected: real splits would lose answers.
- Majority vote. Rejected: it hides a conflict a person should see.

**D4 — Same code, by the recorded fingerprint.** The carry is refused with
`E_CARRY_SOURCE_CHANGED` (exit 2) unless the two runs' `manifestSha` are equal. Because the
fingerprint covers the whole tree, a `--pattern` slice can carry from a full run and the
reverse.

Alternatives considered:
- Hash file contents now. Rejected: it changes the snapshot that resume and
  `W_SOURCE_CHANGED` compare, for one consumer.
- Map lines through a diff. Deferred to a drift change.

The size-only blind spot is recorded under Risks.

**D5 — Run A's target judgments become flags, never answers.**
- When run A has a handoff record, the carry reconciles run A's target (the existing
  `handoff check` classification).
- Keys classified `refuted`, `correction`, or `evidence-only` are matched to run B by run
  A's catalog citation, and hand-added keys by their target entry's citation.
- Each match adds a flag to the run B item: "run A's operator refuted / corrected the rule
  at these lines", or "run B found what run A's operator added by hand". Answers on hand
  keys carry like any other answer.

Alternative considered: apply a refutation as a `skip`. Rejected: the operator refuted run
A's reading, and run B's reading may be the right one.

**D6 — Losses are loud, and a missing target is not fatal.**
- Each run A answer that matches no run B rule is `W_CARRY_UNMATCHED`, naming the key, the
  answer, and the nearest overlapping run B rule if any.
- A run A target that cannot be resolved is `W_CARRY_TARGET_UNREAD`; the answers still
  carry, and only the judgments are skipped.

**D7 — Provenance comes from the stored table, not the packet text.** On ingest, an
entry for a run B rule listed in `carry.json` gets `carriedFrom` (run A's id and keys)
from the table. Text inside the packet can be edited freely, while the marker grammar
stays the only thing ingest trusts. `carriedFrom` is recorded whether the person kept the
carried answer or changed it, because it records what they were shown.

**D8 — One "needs a call" rule.** A rule needs a call when it has a label (defect,
confidence, unjudged P0) or appears in the stored match table. The packet's item
selection, `packet status`, `W_PACKET_OPEN`, and the tracker's `callsNeeded` all use this
one predicate, so the counts never disagree.

Alternative considered: list carried items without counting them as calls. Rejected: each
carried item is a decision someone made before, and leaving it uncounted hides open work.

**D9 — The tracker qualifies rule ids by run.**
- Item records use `<run-dir>:<key>` (for example `run-a:RULE-001`, or
  `run-a:derive-x/h1`) in `rules`, `dispositions`, `parityVerdicts`, `keyTiers`,
  `flaggedRuleIds`, and `refutedKeys`.
- Rollups count distinct qualified ids, and `verified` needs every qualified proposed id to
  have a current passing verdict.
- The run directory is used because the views already name runs by directory.

Alternatives considered:
- Qualify only when two runs collide. Rejected: the view shape would depend on which
  runs exist.
- Key by run id. Rejected: it's unreadable in the views.

**D10 — Verdicts stay with their port.** Nothing is copied into run B's parity store. Run B
gets a fresh target with a new implementation, and a verdict witnessed run A's code. The
deviations behind `expected_diff` travel as their `change` answers.

**D11 — A carry after propose warns; it never redrafts.**
- propose reads answers only while it drafts. When run B's changes already exist, `packet
  build --carry-from` and the ingest of carried answers warn `W_CARRY_AFTER_PROPOSE` per
  affected group, naming `ds2 propose <run-B> --only <slug> --redraft` (D13).
- Re-drafting costs runner calls, so the person chooses which groups are worth it. When
  run B is handed off, its changes are frozen, so the warning says so instead.

Alternatives considered:
- Refuse after propose. Rejected: the answers still back `expected_diff` verdicts and feed
  the tracker.
- Re-propose automatically. Rejected: it spends tokens without asking.

**D12 — Runs are retired by hand.** tracker.toml gains `[[retired]]` entries (run directory
and reason). A retired run is still discovered, appears in the runs table as retired, and
contributes nothing to rungs, rollups, or reconciliation counts. `W_TRACKER_STALE_RETIRED`
lints an entry that names no run, like the stale-exclusion lint.

Alternative considered: retire run A automatically when run B's `carry.json` names it.
Rejected: run B may be a `--pattern` slice, and run A's other files would lose their
coverage silently.

**D13 — `propose --redraft` re-drafts one change.**

Found while applying: no command re-drafted a single change.
- `--force` on a stage command deletes the run's `state.json` and `journal.jsonl`, so every
  cached call is lost.
- Even then, existing change files count as done artifacts.
- `--resume` returns early for a gate-passed change.

`ds2 propose <run> --only <slug> --redraft` works like `--resume`, but first deletes that
group's change directory and its entry in the run state, then drafts the change again. The
journal replays every call whose prompt is unchanged, and calls whose prompts now include
the new answers run fresh. It requires `--only`, and a handed-off run is refused with
`E_HANDOFF_FROZEN`, because its changes are the handoff baseline.

Alternatives considered:
- Make `--resume` re-draft when answers changed. Rejected: it silently re-opens gate-passed
  work on every resume.
- Teach `--force` to keep the journal. Rejected: it changes what "start over" means for
  every stage.

The same reading showed that `ds2 status`'s failed-gate hint named
`ds2 propose <run> --only <slug>`, which `_prepare` refuses on an existing run. It now names
`--resume`, which does re-run a gate-failed change.

## Compatibility

- **Additive:** `carry.json` (only written with `--carry-from`), `DispositionEntry.carriedFrom`
  (optional; older stores load), `packet build --carry-from`, `propose --redraft`, and
  tracker.toml's optional `[[retired]]` list (existing files stay valid).
- A run without a match table behaves exactly as before: no carried items, same counts.
- **Not additive:** the tracker's item records, feature pages, and `data/tracker.json` change
  rule ids to `<run-dir>:<key>`. Generated views only; no hand-edited input changes.
- With two sibling runs of one estate, `verified` now needs every included run's rules to
  be verified. Previously, colliding ids made it depend on whichever rule happened to merge.

## Risks / Trade-offs

- **[The fingerprint compares path and size, not content]** An edit that keeps a file's
  size would pass the guard while shifting meaning (rarely lines). → Every carried item
  still shows both readings, and a person confirms. A content-hash fingerprint can come with
  the drift change. Accepted on purpose (decided 2026-11-06): requiring content hashes would
  stop any existing run, including the Flask run, from carrying.
- **[Overlapping citations pile several rules onto one item]** → Agreement pre-fills, and
  conflicts stay open and visible. The item lists every source rule, so nothing hides.
- **[A re-derived run demotes files in the tracker until its port verifies them]** → This
  is accurate for a fresh target. When run B replaces run A, the person retires run A in
  tracker.toml (D12).
- **[Many carried items make a long packet]** → The Flask run had 20 answers. `--group`
  still scopes the packet, and agreed items need only a glance.

## Migration Plan

None. Apply after the change 7 series. Rollback removes the flag, the stored table, the
carried items, and the qualified tracker ids; `carriedFrom` stays in stores as an ignored
field.
