# Design

## Context

Every downstream effect this change feeds already exists in v2: the artifact drafts embed
fenced rule cards and dependency artifacts (design.md carries Rule Details and Open
Questions; the proposal lists capabilities and impact); the trace sidecars already record
rule → requirement → citation; the dispositions' raw signals are all on the catalog
(`suspectedDefect`, `confidence` + `smeQuestion`, `coverage.p0Unjudged`); and change 2's
tracker data view was written with extensible per-item keys for exactly these columns.
The pattern to mirror is the ncr-port PO packet: generated marker-driven markdown, notes
verbatim, ingest into a JSON record that every consumer then follows.

## Goals / Non-Goals

**Goals:**
- A person's keep/change/skip/not-sure answer captured once, in a record every consumer
  reads (propose, tracker, report)
- The packet deterministic: labels derived from recorded state, never invented; answers
  recorded word for word
- Autonomy preserved: no packet, no block — the pipeline runs keep-by-default and flags
  what went undecided

**Non-Goals:**
- No interactive serve UI (markdown-first; the LAN viewer pattern can render the same
  state later)
- No rule editing from answers — `change` seeds a design decision, never rewrites a rule
- No parity/expected-difference semantics (change 4 consumes dispositions for that)
- No cross-run dispositions — rule ids are run-scoped; a store belongs to one run

## Decisions

**D1 — Optional steering, keep-by-default.** v1 made the packet a pipeline stage a person
completes before render; v2's autonomy contract forbids a human gate. So the store is
optional: absent → every rule is keep (today's behavior); present → skip/change/not-sure
shape the drafts; `W_PACKET_OPEN` records what a person has not decided without blocking.
Alternative: a hard requirement between group and propose. Rejected — it would break
`ds2 run`'s fully autonomous contract.

**D2 — The store is per-run, append-only, latest-wins.** `.derive-spec/dispositions.json`
holds `{ruleId, disposition, note, at, packet}` entries; reads collapse to the newest entry
per rule; ingest appends under the workspace lock and atomically rewrites. Rule ids are
run-scoped (RULE-001 of one run is not RULE-001 of another), so the store never crosses
runs; ids missing from the catalog are reported stale, never silently kept.

**D3 — Marker grammar, tamper-evident by construction.** Every item block sits between
`ds2:item:<id>` markers, every notes region between `ds2:notes:<id>` markers, and the bulk
ids between an explicit `ds2:bulk` marker line. Ingest trusts only what markers delimit:
an answer whose item markers are missing or duplicated is `E_PACKET_TAMPERED`; an id the
catalog does not have is `E_PACKET_UNKNOWN`; two checked boxes on one item is
`E_PACKET_ANSWER`; a checked `change` or `skip` without notes text is
`E_PACKET_NOTE_REQUIRED` (keep/not-sure may go bare).

**D4 — Labels from v2's own signals.** `suspectedDefect` → "possible legacy bug: keep or
fix"; confidence below High → "confirm as described" (with the rule's smeQuestion); a P0
rule in `coverage.p0Unjudged` → "the P0 panel did not judge this rule". A rule can carry
more than one label; the packet lists them all. Nothing else is flagged: clean
High-confidence rules appear only in their group's bulk question (`keep all` /
`not-sure all` — the bulk block may not skip or change; those need individual items).

**D5 — The packet is a deliverable, rebuilt idempotently.** `packet build` writes
`DISPOSITION_PACKET.md` at the output root with a do-not-edit-except-your-answers banner;
rebuilding after an ingest pre-checks recorded answers and reprints recorded notes
verbatim between the notes markers, so iterating never loses work.

**D6 — Downstream is prompt-level, never silent rewriting.** Propose loads the store and
splits each group's rules into active (keep/default) and dispositioned: skipped rules are
excluded from the requirements and passed to the proposal draft as an out-of-scope block
(id, name, reason); `change` notes pass to the design draft as intended decisions;
`not-sure` passes as a spec-affecting Open Question. Requirement text is always the rule's
own THEN. Trace sidecars record each rule's disposition.

**D7 — Tracker columns via the extensible keys.** `join_run` reads a run's store when
present and maps rule ids to items by the same citation join as the other rungs; items
gain `disposition` keys and rollups gain `callsNeeded` (flagged rules) and `decided`
(flagged rules with a recorded disposition) — change 2's contract, no spec change.

**D8 — Zero runner calls.** Build, ingest, status, the joins, and the columns are all
deterministic; the only human in the loop is the person answering the packet.

## Risks / Trade-offs

- [A person answers rarely → the store is usually absent] → that is D1's design: the
  pipeline is complete without it; `W_PACKET_OPEN` and `packet status` make the omission
  visible, never fatal.
- [Rule ids churn if extract re-runs] → stale ids are reported by `packet status`;
  the store is append-only so a re-extraction does not delete history.
- [Bulk not-sure could sweep too widely] → the bulk question names every id it covers,
  and a not-sure is only an Open Question — nothing is dropped by it.

## Migration Plan

None required — all additive: a new store file, a new command group, prompt blocks that
appear only when the store exists, and tracker keys that appear only when runs have
stores. Existing runs and outputs render exactly as before.

## Open Questions

- Whether `packet build` should also emit an ungrouped-rules section when the mechanical
  fallback left rules outside groups (deferred: the partition check already covers this;
  revisit if fallback noise shows up in practice).