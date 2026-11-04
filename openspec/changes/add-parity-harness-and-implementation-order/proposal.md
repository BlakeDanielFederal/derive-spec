# Proposal

## Why

The gate-passed packages tell the rebuilt system *what* to build, but nothing witnesses
that the new system behaves like the legacy one: validation ends at strict spec shape and
the implementer's own tests. The ncr-port effort solved this with a parity harness — same
seeded data on both stacks, same action, outcomes judged against each rule's own expected
result — but bespoke, written from scratch per project, with implementation order negotiated
in prose. Ported from the derive-spec v1 series (change 4, the last), adapted to v2's
architecture: rule cards are the scenarios, the change packages are the units, and —
because change 3 landed first — the `expected_diff` verdict can be unlocked for real, backed
by recorded dispositions instead of by convention.

## What Changes

- **Parity, package-and-record** (execution stays with the project's runtime — the CLI
  never logs in, never drives a database):
  - New `ds2 parity prepare` (zero runner calls): writes into the workspace the generic
    harness (`.derive-spec/parity/harness.py` — iterate scenarios → act via adapters →
    snapshot → reduce to seeded objects → compare → emit verdicts JSON) and the adapter
    seams a project fills in (form-login, JWT client, DB readers, align); harness and
    adapters are written only when absent, so filled-in adapters are never clobbered.
  - Per gate-passed change, `parity prepare` writes deterministic skeletons inside the
    change dir: `parity/scenarios.json` (one entry per rule — key = ruleId, act skeleton
    from the rule's WHEN, `expected` from its THEN), `parity/seed.sql` (generated from the
    data objects the package's rules consume, with fields, source citations, and a
    declared reserved-id range), and `tests/acceptance.md` (a per-rule scenario checklist
    — v2 is target-agnostic by design, so the skeletons are language-neutral contracts;
    framework-specific tests are the implementing project's to add against them).
  - New `ds2 parity record --stdin`: validates verdict keys against the change's
    scenarios and the vocabulary `same` / `meets` / `expected_diff` / `failed`, and
    appends to the run's parity store (`.derive-spec/parity.json`, append-only).
    `expected_diff` is accepted ONLY for rules with a recorded `change` disposition —
    the disposition's note is the expected difference; for any other rule a difference
    is `failed`. `E_PARITY_*` findings for bad keys, bad verdicts, and unbacked
    expected differences.
  - New `ds2 parity status`: per gate-passed change, rules with/without verdicts,
    `W_PARITY_MISSING` for missing ones (exit 1 when any), and the first implementable
    change.
  - The workspace `openspec/config.yaml` gains parity keys (harness path, run command,
    env-referenced connection profiles — never secrets in files, per-package selection
    rule) appended only when absent.
- **Implementation order as data**: the bootstrap change precedes every capability change
  by construction (v2's own ordering principle), and a run may add authored edges in an
  optional hand-edited `analysis/depends.json` (slug → [slugs]); `parity prepare`
  validates edges, refuses cycles with `E_PLAN_CYCLE`, and writes a numbered
  `openspec/INDEX.md` (topological sort, stable tiebreak by slug, parallel changes share
  a tier, do-not-edit banner) regenerated on every prepare. Change names stay stable
  (`derive-<slug>`); each change's acceptance checklist opens with a confirm-deps section
  naming its dependencies.
- Outcomes compare **database state only** — never HTTP codes or message text; the
  ported response catalog is intentionally different.

## Capabilities

### New Capabilities

- `parity-harness`: deterministic parity skeletons (scenarios 1:1 with rules, seeds from
  consumed data objects, acceptance checklists), the shipped generic harness + adapter
  seams, recording and validating verdicts with disposition-backed `expected_diff`,
  `W_PARITY_MISSING`, and the config wiring.
- `implementation-order`: default bootstrap-first edges plus optional authored ones,
  `E_PLAN_CYCLE`, the generated numbered INDEX, and the enforcement surfaces
  (confirm-deps checklist section, first implementable change in `parity status`).

### Modified Capabilities

- `extraction-tracker`: the tracker joins each run's parity store onto items through the
  citation join (per-item `parityVerdicts` keys) and adds a per-feature
  `parityDecided` rollup column — riding the extensible-keys contract, additive only.

## Impact

- Stages touched: none of extract/group/propose's existing logic. A new `parity` command
  group reads the run's state, catalog, trace sidecars, and (for seeds) its data objects;
  writes only the parity home, per-change skeletons, INDEX, and config keys.
- New findings: `E_PARITY_*`, `W_PARITY_MISSING`, `E_PLAN_CYCLE`; no existing codes change.
- Zero runner calls: everything in this change is deterministic — execution (stacks,
  logins, align) stays with the project's runtime, exactly per the referee pattern.
- Out of scope: parity execution itself (adapters are the project's), HTTP/message-text
  parity, cross-run verdicts (a store belongs to one run), and a serve UI.