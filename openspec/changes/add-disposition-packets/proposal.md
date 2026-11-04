# Proposal

## Why

Whether a legacy behavior should exist in the future system is a *product* call, and today
v2 has no recorded home for it: suspected defects and below-High-confidence rules surface
as SME questions in design.md Open Questions (recorded, never decided), and a rule set is
proposed as-is because nothing can say "skip this one." The ncr-port effort solved this with
the PO packet — a generated, marker-driven questionnaire whose answers are ingested into a
record that the proposal and the tracker then follow.

Ported from the derive-spec v1 series (change 3), adapted to v2's architecture and its
autonomy contract: the packet stage is **optional steering**, not a gate. v2 runs fully
autonomous and treats every undecided rule as `keep` (the pipeline's existing default);
a person who wants product control runs the packet loop between grouping and proposing.
A run's flagged rules are exactly the ones a person should see: suspected defects,
below-High-confidence rules with their SME questions, and P0 rules the panel left unjudged.

## What Changes

- New `ds2 packet` command group over a run output directory:
  - `packet build [--group <slug>]` — generates a marker-driven markdown packet (a
    deliverable, `DISPOSITION_PACKET.md`) asking for a person's call on each rule that
    needs one. Built after grouping (per group or for the whole run); never before it.
  - `packet ingest --stdin` — validates the answered packet (markers intact, vocabulary
    `keep` / `change` / `skip` / `not-sure`, notes captured word for word) and records the
    answers.
  - `packet status` — what needs a call, what is decided, per group.
- New **dispositions** store, per run: `.derive-spec/dispositions.json` — append-only with
  the latest answer per rule winning. Rule ids are run-scoped (RULE-NNN from that run's
  catalog), so a recorded disposition never crosses runs; ids the catalog no longer has
  are reported as stale.
- **Deterministic item labels** — the packet invents no calls; every item names why it
  needs a person, derived from state the pipeline already recorded: a `suspectedDefect` →
  "possible legacy bug: keep or fix"; confidence below High → "confirm as described" with
  its SME question; a P0 rule the panel did not judge → "the P0 panel did not judge this
  rule". Clean High-confidence rules enter only as a per-group bulk question
  ("keep them all?"), never individually.
- **Downstream consumers** (why the store exists):
  - `skip` (note required) — the rule is excluded from the change's requirements and
    listed in the proposal's out-of-scope section with its recorded reason; the trace
    sidecar records the disposition;
  - `change` (note required) — the note is passed to the design draft as an intended
    decision ("record in design.md Decisions; requirement text stays the rule's own") —
    a change answer never rewrites a rule;
  - `not-sure` — passed to the design draft as a spec-affecting Open Question;
  - `keep` (or no store at all) — the default the pipeline already runs on.
- `propose` warns `W_PACKET_OPEN` per group whose flagged rules lack recorded
  dispositions — a warning, never a gate: an unanswered packet never blocks a run.
- Tracker integration rides the extensible per-item keys: items gain `disposition`
  joins from the runs' stores, and per-feature rollups gain "calls needed / decided"
  columns.

## Capabilities

### New Capabilities

- `disposition-packets`: the optional packet loop — deterministic item selection and
  labels, the marker grammar, ingest validation and the dispositions store, the
  keep/change/skip/not-sure downstream effects on propose, `W_PACKET_OPEN`, and the
  tracker's disposition columns.

### Modified Capabilities

<!-- None: extraction-tracker's spec was written with room for extensible per-item keys
     (change 2), so adding them is compatible, not a modification. -->

## Impact

- Stages touched: `propose` reads the store (optional) and passes disposition blocks to
  the artifact drafts; `tracker` joins the stores. A new `packet` command group reads
  rules_result.json, GROUPINGS.json and coverage state; writes the packet (a deliverable
  in the output root) and the store (workspace state). No changes to extract, group, or
  the runner layer.
- New findings: `E_PACKET_*` (unknown id, tampered marker, bad vocabulary, multiple
  answers, missing required note — exit 2 for malformed input) and `W_PACKET_OPEN`;
  no existing finding code changes.
- Zero runner calls: packets are generated and ingested deterministically — the human
  reads and answers; no model is involved.
- Out of scope: parity and `expected_diff` semantics (change 4 consumes dispositions),
  editing rules from answers (a `change` answer never rewrites the rule), an interactive
  serve UI (markdown-first), and packets across runs (a store belongs to one run).