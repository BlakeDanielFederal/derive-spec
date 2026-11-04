# Design

## Context

Every downstream effect this change feeds already exists: proposal plans carry decisions
(options / recommendation / `if_unanswered`), deferred questions with `spec_affecting`, and
out-of-scope entries; render already excludes reviewer-rejected statements from requirements;
review marks and referee/panel answers live on ledger entries with a history sequence, and
`review.dispute_reasons`/`disputed_unresolved` already compute "two readers disagree".
Statements carry draft-only `absence` (`st.get("absence")`), and rule cards carry grounded
`suspected_defect`. Change 2's tracker data view was designed with room for later columns.
The pattern to mirror is the ncr-port PO packet: generated marker-driven markdown, notes
verbatim, `po_packet.py ingest` into a JSON record the plan follows.

## Goals / Non-Goals

**Goals:**
- A person's keep/change/skip answer captured once, in a record every consumer reads
- The packet stage deterministic: labels derived, never invented; answers recorded verbatim
- Both scopes from one mechanic (per-slice is the flow; repo-wide reuses it with context
  questions)

**Non-Goals:**
- No interactive serve UI (markdown-first; a view over the same state can come later)
- No statement editing from answers — `change` seeds a decision, never rewrites text
- No parity/expected-difference semantics (change 4 consumes dispositions for that)
- No change to review marks, judge/referee recording, or ledger formats

## Decisions

**D1 — The dispositions store is append-only JSONL with a sequence.** One record per
answer: `{statement_id, disposition, note, decided_by, at, seq, scope}`, stored at
`.derive-spec/dispositions.jsonl` beside `submissions.jsonl` (workspace state, never a
deliverable). Latest-per-statement wins, computed on read — the same order discipline the
referee dispute check uses (history index, not timestamps). Alternative: fields on ledger
entries — rejected: dispositions are answers about statements, not verification results of
them, and mixing stores is exactly the axis confusion review marks exist to avoid.

**D2 — Marker grammar mirrors the PO packet.** `<!-- ds-item ORD-001 start -->` ...
`<!-- ds-item ORD-001 end -->` around checkbox lines (`- [ ] keep`, `- [ ] change`,
`- [ ] skip`, `- [ ] not sure`), notes between `<!-- ds-notes ORD-001 -->` and
`<!-- ds-notes-end -->`; context questions carry their own `ds-question` markers. Ingest
re-locates every marker (byte-level, not re-rendered), so an edited marker is caught by
structural mismatch (`E_PACKET_MARKER`), an unknown id by `E_PACKET_UNKNOWN_ID`, a
hand-added line by the checkbox scan (`E_PACKET_VOCAB`). Malformed input structure (not
valid against the packaged ingest schema) is exit 2; semantic rejects are findings, exit 1.

**D3 — Rebuild is answer-preserving.** `packet build` re-renders checked boxes and recorded
notes from the store, so a rebuilt packet never loses prior answers (the PO packet's
"untouched items stay open" rule, plus positive restoration of answered ones). A stale
packet's answers are still accepted by ingest if the statement is live and its requirement
hash matches what the packet was built from (`E_PACKET_STALE` otherwise) — the referee
`check` discipline.

**D4 — Labels computed by a pure function of recorded state.** `labels(entry, statement)`:
defect → "possible legacy bug: keep or fix"; judge partial/contradicted → "confirm as
described"; `disputed_unresolved` → "two readers disagree"; `absence: true` → "absence
claim, unproven". Empty labels = bulk-eligible: the per-slice packet says "no individual
calls" and the repo-wide packet groups them only under agent-proposed business questions.
The function is shared by `packet build` and the tracker's calls-needed count so the two can
never disagree.

**D5 — Skip, change, not-sure consumers ride existing plan machinery.** `proposal submit`
seeds: skip → an out-of-scope entry citing the statement with the recorded reason (the
existing out_of_scope array); change → a decision with the note as context and `if_unanswered`
defaulting to "keep the legacy behavior" (the conservative default; options are the
decider's to fill); not-sure → a deferred question with `spec_affecting: true`. `render`
already excludes statements by ledger status — skip adds an exclusion that is *not* a
rejection: the statement stays live in the ledger (auditability) but the render filter treats
"actively skipped" like rejected for requirement purposes, while `proposal facts`/`check`
list it under dropped-with-reason. Alternative: flip ledger status — rejected: that destroys
the audit trail and collides with review semantics.

**D6 — `P_PACKET_OPEN` / `E_PACKET_OPEN` mirror the gap discipline.** `proposal check`
warns `P_PACKET_OPEN` with the count of undispositioned live statements; `proposal submit`
refuses a plan whose package has undecided items with `E_PACKET_OPEN`, exactly as
`E_PLAN_GAPS` treats unanswered gaps. The gate is the plan submission, not render — a
package can render mid-conversation; it cannot be *finished* with open calls.

**D7 — Packet home is a deliverable; answers are state.** Generated packets root at
`<output root>/packets/` (`packets/<module>-<fp>.md`, `packets/all.md`), following the
change-1 output resolution like reports and the tracker home. Ingest reads a packet from
stdin (agents pipe it) or `--packet PATH`; the store never lives in the packet home.

**D8 — Context questions are proposed, then confirmed.** The repo-wide packet opens with
questions generated from the plan themes (`agent proposes`); a question takes effect only
once a person answers it inside the packet (the F1-F4 gating), recorded in the store with
`scope: context`. Question answers are reportable (`packet list --json`) but gate nothing
mechanically in this change — they are context for the humans working the packet; gating
parts of packets becomes useful when repo-wide packets get large, and the store shape
supports it from day one.

**D9 — Tracker columns are additive data.** `tracker build` reads
`labels()` and the dispositions store: per-item `calls_for` and `disposition` keys, per-slice
`calls_needed` / `calls_decided`. The extraction-tracker spec's data view was written to
leave room for later columns, so no tracker requirement changes; its tests extend, not
modify.

**D10 — Compatibility (repo rule).** All additive: no existing store, finding, or command
behavior changes; `P_PACKET_OPEN` appears only for packages that opt into the stage (any
package with dispositions recorded — until a disposition exists the check stays silent, so
existing workspaces and the pilot packages are unaffected). Stale state: ingest's
requirement-hash check (`E_PACKET_STALE`) catches packets built before a revision, the same
discipline as referee briefs.

## Risks / Trade-offs

- [Two answer channels (markdown packet vs future interactive view) could diverge]
  → both record through `packet ingest`'s validation into one store; the view is a render,
  never a writer.
- [Bulk-eligible statements getting no packet line at all could hide a needed call]
  → the per-slice packet states the count it skipped; the repo-wide packet groups them under
  proposed questions; the tracker's calls-needed column is the backstop that never depends on
  packets having been built.
- [A person marking `skip` then the plan author disagreeing] → skip is a recorded product
  decision like any other; revisiting it is a new disposition (history preserved), and the
  out-of-scope entry cites the decider and date.
- [`change` decisions could pile up unowned] → seeded decisions carry `decide_by` defaults
  and `if_unanswered` (conservative keep), the same ratification discipline as every other
  decision.

## Migration Plan

None required (D10). Skills pick up the packet step on the next `init --force`.

## Open Questions

- Whether the interactive packet view should live in the tracker home or a separate viewer —
  decided when change 4's harness views give a natural host; the store shape does not depend
  on it.
- Whether context-question answers should gate parts of repo-wide packets mechanically —
  deferred until a real repo-wide packet gets large enough to need it (D8 records the
  support).