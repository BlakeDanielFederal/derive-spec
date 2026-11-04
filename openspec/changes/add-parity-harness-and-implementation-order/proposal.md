# Proposal

## Why

The rendered proposal packages tell the modernized repo *what* to build, but nothing witnesses
that the new system behaves like the legacy one: validation ends at unit tests the implementer
writes and a review read-through. The ncr-port effort solved this with a parity harness — same
seeded data on both stacks, same user action, database-state outcomes judged against each
statement's own expected result — but that harness was bespoke code that had to be written from
scratch, and implementation order was negotiated in prose (the pilot's history/assignment
sequencing rounds) with no mechanical enforcement.

This change (4 of 4 in the 2026-10-26/11-03 exploration series, after the tracker and
disposition packets) makes both mechanical: derive-spec generates parity scenarios and seeds
from its verified statements, ships the harness, records verdicts, and enforces implementation
order from authored dependency edges.

## What Changes

- **Parity, package-and-record** (execution stays with the project's runtime, per the referee
  pattern):
  - `render` additionally writes, into the workspace (`.derive-spec/parity/`): the generic
    harness script, adapter stubs (form-login client, JWT client, oracle/postgres readers,
    align), and per-package `parity/` skeletons — `scenarios.json` generated 1:1 from the
    accepted statements' WHEN/THEN scenarios (act skeleton, expected from the THEN), and
    `seed.sql` generated from the tables the package's evidence touches, with a declared
    reserved-id range.
  - New `parity record --stdin`: validates scenario keys against the package, verdict
    vocabulary (`same` / `meets` / `expected_diff` / `failed`), and stores verdicts on the
    ledger entries (new `parity` records). New findings for bad keys/verdicts
    (`E_PARITY_*`).
  - `proposal check` warns `P_PARITY_MISSING` when a package's live statements lack parity
    results; `handoff` closes scenario obligations on parity verdicts.
  - The output root's `openspec/config.yaml` is written by render (when absent) with parity
    instructions: harness location, run command, connection profiles (env-var references
    only), how to pick each package's scenarios/seed, and validation rules for tasks.
  - Outcomes compare database state by default — never HTTP codes or message text (the ported
    catalog is intentionally different).
- **Implementation order**: plans gain `depends_on` (package ids, validated on
  `proposal submit`, `E_PLAN_CYCLE` on cycles); a topological sort generates a numbered
  `openspec/INDEX.md` (do-not-edit banner, parallel groups share a tier); change names stay
  stable (`derive-<module>-<fp>`); each package's tasks.md opens with a confirm-deps-complete
  task; `handoff plan --next` names the first package whose dependencies are done.
- **Unit tests per package**: `render` writes `tests/` skeletons into each package, one file
  per statement group in the target's framework idiom (the tasks generator's MockMvc/H2
  knowledge), keyed to statement ids and scenarios; implementation makes them pass (promotes
  the parked executed-test-closure follow-up into the package shape).

## Capabilities

### New Capabilities

- `parity-harness`: generating parity scenarios (1:1 with statement scenarios) and seed
  skeletons from slice-touched tables; the shipped generic harness + adapter SDK; recording
  and validating verdicts on the ledger; `P_PARITY_MISSING`; the openspec config wiring that
  makes parity the validation step.
- `implementation-order`: `depends_on` on plans with cycle detection, the generated numbered
  index, and the enforcement surfaces (opening task, `handoff plan --next`).
- `package-tests`: generated spec-aligned unit-test skeletons per proposal package, in the
  target framework idiom.

### Modified Capabilities

<!-- None yet. `handoff`'s spec deltas (obligation closure on parity, the opening task) will
     be written when this change's turn in the queue arrives; see Impact. -->

## Impact

- Stages touched: proposal (`depends_on`, `E_PLAN_CYCLE`, `P_PARITY_MISSING`), render (parity
  skeletons, seed, tests, INDEX, config.yaml, harness into the workspace), handoff (opening
  task, `--next`, skill instructions), a new parity stage between render and handoff. No
  changes to graph, assign, context, submit, judge, referee, review.
- New packaged schemas: parity submission + verdict (contracts with installed skills — skill
  updates ride the installer manifest; the handoff skill text gains the config-wiring
  instructions).
- Ledger: additive `parity` records; no format changes to statements, bundles or index.
- Existing workspaces: `depends_on` absent = no constraint; INDEX and config.yaml are
  generated additions; nothing relocates (the `output_dir` deliverables/state split stands;
  parity is a split/port-mode feature — the modernized repo is the target by definition).
- Out of scope: the extraction tracker (change 2), disposition packets (change 3, whose
  `change` answers later become the `expected_diff` source), the two-repo reframe of the setup
  skill and README (separate small text change), parity *execution* itself (stacks, logins,
  align — the project's runtime), and HTTP/message-text parity beyond DB state.