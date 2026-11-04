# Proposal

## Why

Whether a legacy behavior should exist in the future system is a *product* call, and today it
has no recorded home: the pilot negotiated keep/change/skip through PM reviewer rounds
(chemistry's 8 decisions, history's 12, all prose), and "out of scope" entries were written ad
hoc. The ncr-port effort solved this with the PO packet — a generated, marker-driven
questionnaire whose answers are ingested into a record the plan and tests then follow. This
change (3 of the series) brings that mechanic into the pipeline as a first-class stage, with
the vocabulary and downstream effects settled in the 2026-10-26 exploration: keep / change /
skip / not-sure, per slice, decided before the proposal renders.

## What Changes

- New `derive-spec packet` command group:
  - `packet build` — generates a marker-driven markdown packet asking for a person's call on
    each statement that needs one. Per-slice (`--module M --fp F`) is **the pipeline flow**:
    built after judge/referee, ingested before the proposal plan. A repo-wide packet
    (`--all`) reuses the same mechanics and opens with context questions (the F1-F4 pattern:
    agent proposes them from themes, a person confirms).
  - `packet ingest --stdin` — validates the returned packet (markers intact, vocabulary
    keep/change/skip/not-sure, notes captured word for word) and records answers.
- New **dispositions** store, separate from review marks: review marks say *is this statement
  grounded*; a disposition says *should this behavior exist in the future system*. Append-only
  with a history sequence; the latest answer per statement wins.
- **Deterministic item labels** — the packet build invents no calls; every item names why it
  needs a person: grounded `suspected_defect` → "possible legacy bug: keep or fix"; judge
  `partially_supported`/`contradicted` → "confirm as described"; an unresolved referee/panel
  dispute → "two readers disagree"; draft-only `absence: true` → "absence claim, unproven".
  Clean supported core rules are bulk-eligible and enter only when the packet groups them
  into a business question.
- **Downstream consumers** (the reason the stage exists):
  - `skip` is auditable — the statement stays in the ledger, renders into the proposal's
    out-of-scope section with its recorded reason, and is excluded from active requirements;
  - `change` + note seeds a proposal decision (existing options / recommendation /
    `if_unanswered` machinery) — it never silently edits the statement;
  - `not-sure` feeds the existing deferred questions with `spec_affecting`;
  - `keep` flows straight into spec.md with the disposition recorded.
- `proposal check` reports `P_PACKET_OPEN` when live statements of the package have no
  recorded disposition (a warning in the pilot spirit, an error alongside the plan check when
  the plan is submitted with undecided items).
- Tracker integration rides change 2's extensible-columns hook: per-item records gain
  `disposition` keys and per-slice rollups gain "calls needed / decided" columns — no tracker
  spec changes.

## Capabilities

### New Capabilities

- `disposition-packets`: the packet stage — deterministic item selection and labels, the
  marker grammar, ingest validation and the dispositions store, the skip/change/not-sure
  downstream effects, `P_PACKET_OPEN`, and the tracker's disposition columns.

### Modified Capabilities

<!-- None: extraction-tracker's spec was written with room for later columns (change 2's
     extensible-data requirement), so adding them is compatible, not a modification. -->

## Impact

- Stages touched: a new packet stage between judge/referee and proposal; reads ledger, judge
  and referee state; writes the packet (a deliverable under the output resolution) and the
  dispositions store (workspace state). `proposal check` gains `P_PACKET_OPEN`;
  `proposal submit` validates dispositions when seeding decisions and deferred questions;
  render consumes skip → out-of-scope. No changes to graph, assign, context, submit, judge,
  referee, review logic, and no statement/ledger format changes (dispositions live in their
  own store).
- New packaged schema: the packet-ingest submission (a contract with installed skills — lands
  with a compatibility note; the proposal/draft skills' text gains the packet step, riding the
  installer manifest).
- New findings: `E_PACKET_*` (unknown id, tampered markers, bad vocabulary — exit 2 for
  malformed input, findings for semantic rejects) and `P_PACKET_OPEN`.
- The pilot packages' reviewer rounds become shorter by design: rounds confirm, the packet
  decides.
- Out of scope: the extraction tracker (change 2), parity and `expected_diff` semantics
  (change 4 consumes dispositions for expected differences), an interactive serve UI
  (markdown-first; a view renders over the same state later), and editing statements directly
  from answers (a `change` answer never rewrites the statement).