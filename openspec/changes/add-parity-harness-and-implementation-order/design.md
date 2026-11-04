# Design

## Context

The ncr-port parity harness (2026-11-01 run) proved the shape: identical seeded data on both
stacks (seed.sql applied to tsca-db, `stack.sh legacy-db align` copying the rows into Oracle),
the same user acting on both systems, and outcomes that reduce each database snapshot to what
one rule decides. Three verdicts — each side against the rule's own expected outcome, plus
same/different from the plugin's compare.py — with event-type history as context, never the
verdict. Outcomes compare database state, never HTTP codes or message text. Every ingredient
maps to something derive-spec already has: statements carry verified WHEN/THEN scenarios, the
index knows every table a slice touches (`touches_table`, bundles carry `linked.tables`),
`W_FLOW_UNPROVEN` already proves reads/writes claims against known tables, and the pilot
plans already encode order in prose ("builds or reuses — whichever lands first").

The canonical model (settled 2026-11-03): two repos always — the modernized repo starts empty
and ends with `openspec/` (numbered package index; per-package proposal/design/tasks/specs,
`seed.sql`, `tests/`; config.yaml wiring parity into validation) plus `.derive-spec/` as the
workspace (extraction state and the parity harness itself).

## Goals / Non-Goals

**Goals:**
- Generated, verified parity artifacts (scenarios, seeds, tests) — never hand-authored from
  scratch per project
- Verdicts recorded where every other check already lands (ledger → proposal check → handoff)
- Implementation order as data: authored edges, generated numbers, stable names
- Execution, stacks and credentials stay with the project's runtime

**Non-Goals:**
- No parity execution engine in derive-spec (no login flows, no DB drivers beyond the shipped
  adapter stubs, no `align` step)
- No HTTP/message-text parity beyond database state
- No disposition integration yet (change 3 supplies `expected_diff` sources later; parity
  ships same/meets-only until then)
- No renumbering of change names; the optional directory badge at handoff is deferred

## Decisions

**D1 — Package-and-record, per the referee pattern.** derive-spec generates skeletons,
verifies them, records verdicts, and enforces them in checks; the run lives in the project
runtime via adapters. Alternative: a `parity run` command driving both stacks. Rejected —
login flows, stack lifecycle and live databases are per-project environment facts; owning
them is what made the port tracker a one-off, and the referee pattern already proved the
CLI-verifies/host-runs split works for exactly this kind of bespoke execution.

**D2 — One harness, workspace-central.** `.derive-spec/parity/harness.py` (generic runner:
iterate → act via adapters → snapshot → reduce → compare → emit verdicts JSON) plus
`adapters/` stubs (form-login client, JWT client, oracle/postgres readers, align). Per-package
artifacts (`parity/scenarios.json`, `seed.sql`) live inside each change dir. Alternative:
a harness inside every package. Rejected — one harness, many packages; the adapter seam is the
same SDK pattern as change 2's inventory extractors, so projects plug in per-system code
without bespoke harness forks.

**D3 — Scenario grain: 1:1 with statement scenarios.** Key = `statement id + scenario name`;
WHEN seeds the act skeleton, THEN becomes `expected` (system-independent, per the ncr-port
finding that judging each side against the rule — not against each other — is how expected
differences stay expressible). Alternatives: one per statement (loses refused/scheduled-style
edge cases), agent-selected subsets (coverage becomes judgment). Rejected both.

**D4 — Verdict vocabulary and records.** `same` / `meets` / `expected_diff` / `failed`, plus
run id and date, stored on the ledger entry as additive `parity` records via
`parity record --stdin`; invalid keys or verdicts are `E_PARITY_*` findings. `proposal check`
warns `P_PARITY_MISSING` (like `P_REFEREE_MISSING`); handoff closes scenario obligations on
parity verdicts. `expected_diff` ships in the vocabulary now but stays unusable-by-convention
until change 3's dispositions supply the amendment text.

**D5 — Outcomes are database state, from tables the slice already touches.** The reducer
skeleton only names tables in the package's `linked.tables`; `seed.sql` is generated with those
tables and a declared reserved-id range (the ncr-port `P-99-NNNN` convention), and the CLI
verifies on record that every seeded table is one the evidence touches (`E_SEED_TABLE_UNTOUCHED`
on mismatch). Message-literal parity is out: statements ground message text for the spec, but
the ported response catalog is intentionally different.

**D6 — Connections are env-referenced profiles, never secrets in files.** The config.yaml
carries profile names + kinds (oracle/postgres, form/jwt) with env-var references; the harness
resolves them at run time. Align (copying the seed between the two databases) is the project
runtime's job.

**D7 — Order: author edges, generate numbers, keep names stable.** Plans gain `depends_on`
(package ids, validated at `proposal submit`; cycles are `E_PLAN_CYCLE`), seeded from the setup
tasks that already encode "whichever lands first builds it." A topological sort (stable
tiebreak by package id) writes `openspec/INDEX.md` with a do-not-edit banner; parallel
packages share a tier (diamonds survive). Change names stay `derive-<module>-<fp>` — OpenSpec
machinery is name-keyed, and renames churn every reference mid-flight. The zero-padded
directory badge at handoff is a deferred cosmetic. Stale detection: INDEX regenerates on every
render, and edges naming unknown packages are reported (the mapping-health lint pattern).

**D8 — Enforcement surfaces.** Each package's tasks.md opens with a "confirm every
`depends_on` package is complete" task; `handoff plan --next` names the first implementable
package; the extraction tracker (change 2) later surfaces it as a rollup column.

**D9 — Unit-test skeletons per package, in the target's idiom.** `render` writes
`tests/` into each change dir — one file per statement group, keyed to statement ids and
scenarios, in the framework the tasks generator already knows (MockMvc/@SpringBootTest vs
persistence contexts). Implementation makes them pass; this promotes the parked
executed-test-closure follow-up into the package shape.

**D10 — config.yaml written only when absent.** Render creates the output root's
`openspec/config.yaml` (context: harness path, run command, connection profiles, per-package
selection rule "your package's own parity/ dir"; rules for tasks: a scenario task closes only
on parity pass or expected difference). It never overwrites an edited file — it appends
missing parity keys under the workspace lock instead, so the two-repo layout's handoff
instructions (already decided) can merge into an existing config safely.

**D11 — Compatibility (repo rule).** Everything is additive: `depends_on` absent = no
constraint; `parity` records are new ledger fields; INDEX, config.yaml, `tests/` and parity
skeletons are new generated files; existing split workspaces render exactly as before until
they adopt the pieces. No statement, bundle or index format changes, so no migration. Stale
state: regenerated artifacts carry the do-not-edit banner and a build stamp (source commit +
plan ids), the same provenance rule as the port tracker's generated pages.

## Risks / Trade-offs

- [Scenario volume: a 60-statement package with ~3 scenarios each yields ~180 parity cases]
  → generation is free but adapter/act work is not; the INDEX's parallel tiers and the
  tracker's per-slice rollups keep the queue visible, and scenarios.json is a skeleton the
  project can grow into incrementally.
- [Parity requires live legacy + modernized stacks, which not every environment has]
  → `P_PARITY_MISSING` is a warning, not an error — parity degrades gracefully to
  unit-tests-only validation; the harness refuses nothing, it just reports nothing.
- [Generated test skeletons in the wrong idiom for a non-Spring target]
  → the tasks generator's idiom knowledge is table-driven (MockMvc/H2 today); new idioms are
  data additions, and `tests/` skeletons are proposals, not contracts — implementers rewrite
  freely as long as statement keys survive.
- [depends_on authored late or wrong] → `E_PLAN_CYCLE` catches cycles; edges to unknown
  packages are linted; `handoff plan --next` surfaces unmet deps by name before work starts.

## Migration Plan

None required — all changes additive to existing workspaces (D11). Skills pick up the new
text on the next `init --force`; the handoff skill's config-wiring instructions ride the same
installer manifest.

## Open Questions

- The optional zero-padded directory badge stamped at handoff (D7's deferred cosmetic): decide
  at apply time whether the visible number justifies the rename risk.
- Whether `expected_diff` should require a disposition reference (change 3) once both exist —
  a small validation question that cannot be settled before packets land.