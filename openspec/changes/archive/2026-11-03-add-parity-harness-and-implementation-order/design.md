# Design

## Context

Every ingredient maps to something v2 already has: rule cards carry verified WHEN/THEN
scenarios (the scenario grain), the change packages are the units (their gate-passed rule
sets are in state and trace sidecars), the data objects catalog names what the package's
rules consume (the seed denominator), the dispositions store carries recorded `change`
notes (the expected-difference source v1 had to defer), and the tracker's extensible-keys
contract is waiting for the columns. The pattern to mirror is the ncr-port parity harness
(2026-11-01 run) made mechanical, plus v1's D1 referee-pattern split: the CLI generates,
verifies, and records; the project's runtime executes.

## Goals / Non-Goals

**Goals:**
- Generated, deterministic parity artifacts — never hand-authored per project
- Verdicts recorded where every other check lands (stores → status → tracker)
- Implementation order as data: default edges by construction, authored edges optional,
  numbers generated, names stable
- Execution, stacks, and credentials stay with the project's runtime

**Non-Goals:**
- No parity execution engine in ds2 (no login flows, no DB drivers, no align step)
- No HTTP/message-text parity beyond database state
- No framework-idiomatic test stubs (v2 is target-agnostic; the acceptance checklist and
  scenarios.json are the contracts; v1's MockMvc/H2 knowledge is deliberately not ported)
- No cross-run verdicts — a store belongs to one run

## Decisions

**D1 — Package-and-record, per the referee pattern.** `ds2 parity prepare` generates
skeletons, `record` validates and stores, `status` reports; execution lives in the project
runtime via adapters. Alternative: a `parity run` command driving both stacks. Rejected —
login flows, stack lifecycle, and live databases are per-project environment facts.

**D2 — One harness, workspace-central, write-once.** `.derive-spec/parity/harness.py`
(generic runner: iterate → act via adapters → snapshot → reduce → compare → emit verdicts
JSON) plus `adapters/` seams (form-login client, JWT client, DB reader, align). Prepare
writes harness and adapters only when absent — adapters are meant to be filled in, so a
regenerate never clobbers a project's work. Per-package artifacts live inside each change
dir.

**D3 — Scenario grain: 1:1 with rules.** Key = ruleId; the rule's WHEN seeds the act
skeleton, the THEN becomes `expected`. One scenario per rule (a rule card is one
behavior); edge cases from the card ride along as context lines. Alternative: one per
statement with scenario subsets. Rejected — v2's cards are already single-behavior.

**D4 — Verdict vocabulary with a real `expected_diff`.** `same` / `meets` /
`expected_diff` / `failed`, appended to `.derive-spec/parity.json` with run id and date.
`expected_diff` is accepted only for rules carrying a recorded `change` disposition —
the note is the expected difference; for any other rule a genuine difference is `failed`.
(v1 had to ship this convention-locked; change 3 landing first means v2 implements the
real thing.) Invalid keys or verdicts are `E_PARITY_*`.

**D5 — Seeds from consumed data objects.** `seed.sql` is generated from the data objects
the package's rules consume (catalog `consumedBy` joined to rule names), each object named
with its source citation, fields listed, and a declared reserved-id range. Generation is
from the same state the specs came from, so a seed can never name an unconsumed object —
v1's `E_SEED_TABLE_UNTOUCHED` check becomes unnecessary rather than ported.

**D6 — Outcomes are database state, from objects the seed names.** The harness template's
reduce step only consults the seeded objects; message text and HTTP codes are explicitly
out (the ported response catalog is intentionally different).

**D7 — Connections are env-referenced profiles, never secrets in files.** The workspace
`openspec/config.yaml` carries profile names + kinds with env-var references; prepare
appends the parity keys only when absent (never overwrites an edited config). Align
(copying seed between databases) is the runtime's job.

**D8 — Order: default edges by construction, authored edges optional, numbers generated.**
Every capability change depends on the bootstrap change when one exists — v2's own
ordering principle, recorded in the proposal's Why since change one. A run may add edges
in an optional hand-edited `analysis/depends.json` (`slug → [slugs]`); prepare validates
them (unknown slugs warn, cycles are `E_PLAN_CYCLE`), topologically sorts with a stable
tiebreak by slug, and writes the numbered bannered `openspec/INDEX.md` (parallel changes
share a tier). Change names stay `derive-<slug>` — never renumbered.

**D9 — Enforcement surfaces.** Each change's acceptance checklist opens with a
confirm-deps section naming its dependencies and INDEX number; `parity status` names the
first implementable change (the first whose dependencies are all gate-passed). v1 put a
confirm-deps task inside tasks.md; v2 proposes tasks before deps are known, so the
checklist — written by prepare — is the surface that carries it.

**D10 — Acceptance checklists instead of framework stubs.** `tests/acceptance.md` per
change: one section per rule (Given/When/Then, edge cases, "closes on parity
`same`/`meets`, or on a disposition-backed `expected_diff`"). v1's framework-idiomatic
skeletons assumed a known stack; v2 is target-agnostic, so the checklist plus
machine-readable `scenarios.json` is the contract, and projects hang their real test
frameworks off those keys.

**D11 — Compatibility (repo rule).** Everything is additive: a new store, new generated
files, config keys only when absent, tracker keys and one rollup column, a new command
group. Existing runs and outputs are untouched until `parity prepare` runs.

## Risks / Trade-offs

- [Scenario volume: a 35-rule change yields 35 parity cases] → generation is free;
  adapter/act work is the project's, and scenarios.json is a skeleton the project grows
  into incrementally.
- [Live legacy + modernized stacks are not always available] → `W_PARITY_MISSING` warns;
  parity degrades gracefully to spec-shape + acceptance-checklist validation; the
  harness refuses nothing, it reports nothing until fed verdicts.
- [Authored edges go stale when slugs change] → unknown slugs warn by name at prepare;
  INDEX regenerates every prepare so staleness surfaces immediately.
- [expected_diff backed by a wrong disposition note] → the note is a person's recorded
  product decision; the verdict carries it verbatim into the store for review — the same
  trust chain as the dispositions themselves.

## Migration Plan

None required — additive only (D11).

## Open Questions

- Whether `parity prepare` should also emit a starter `depends.json` (commented, empty)
  for discoverability, or stay invisible until needed — defaulting to invisible until a
  real estate needs authored edges.