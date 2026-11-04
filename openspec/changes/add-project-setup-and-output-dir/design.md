# Design

## Context

Today every deliverable roots at the workspace root: `render_change` builds
`<ws>/openspec/changes/derive-<module>-<fp>/`, `render_baseline` writes
`<ws>/openspec/specs/...`, the gate runs `openspec validate --strict` with `cwd=ws.root`,
and review-facing reports write to `ws.reports_dir`. Path config is `source_root` /
`target_root` in `derive-spec.yaml`, each `anchor()`ed (relative → workspace root,
absolute/`~` as given), resolved flag > yaml > workspace root by `resolve_source` /
`resolve_target`, and set via `configure` (which validates `is_dir()` and preserves other
keys). Skills ship from one asset per skill (`installer.SKILLS`) to all three agents with a
sha256 manifest that keeps re-init safe.

## Goals / Non-Goals

**Goals:**
- One new config key, `output_dir`, resolved and validated exactly like the existing keys.
- Deliverables (rendered OpenSpec tree, review-facing reports) relocate under `output_dir`;
  workspace state never does.
- A `derive-spec-setup` skill that gets a bare legacy repo to a working project using
  single-repo defaults, without breaking the split layout.

**Non-Goals:**
- No extraction tracker, inventory SDK, disposition packets, or `tracker.toml` (changes 2
  and 3). This change only establishes where deliverables land and the first-run flow.
- No new statement/render formats; rendered content is byte-identical, only rooted elsewhere.
- No relocations of `.derive-spec/` state (ledger, bundles, index, assignments,
  traceability sidecars, proposal stores).

## Decisions

**D1 — `resolve_output(ws_root, explicit)` mirrors the existing resolvers.** Same
`anchor()` semantics, same precedence (`--output-dir` flag where offered, else yaml, else
the previous default = workspace root). `configure --output-dir` stores the value as given
and shows it in both text and `--json` output (which gains `output_dir`/`output` fields —
additive, no consumer breaks). Alternative considered: reusing `target_root` as the output
root. Rejected — target answers "where does modernization code live", not "where do specs
land"; single-repo mode needs them independently.

**D2 — Deliverables/state cut.** Only two artifact families follow `output_dir`: the
rendered OpenSpec tree (`openspec/` under the output root) and the report writers
(`render/reports.py` plus `assign clusters`' `clusters.md`). Everything else stays in
`.derive-spec/`, which is git-excluded and tool-managed. (Found during apply: `handoff
report` emits JSON to stdout only, so it has no file to relocate.)
Rationale: specs and reports are repo content a legacy project wants under `docs/`; state is
not. Alternative considered: move proposals too. Rejected — `.derive-spec/proposals/*.json`
is pipeline state consumed by `proposal check`, not a deliverable (the rendered artifacts
are its deliverable form).

**D3 — `configure --output-dir` creates a missing-but-creatable directory.** Unlike
`source_root` (which must exist because evidence lives there), `docs/` commonly does not
exist yet at setup time, so existence is not required; an uncreatable path (missing parent
that cannot be made, a file in the way) is a usage error (exit 2) as the spec requires.
Writes under the output root reuse `atomic_write_*`.

**D4 — The gate follows the output root; no scaffold-writing is needed.** `render_change`'s
base (`<out>/openspec/changes/...`) itself creates the `openspec/` directory that makes the
output root resolvable as an OpenSpec project, so `gate.run` just takes the resolved output
root as its cwd. Name-based validation and the zero-items failure are unchanged.
Alternative considered: write a minimal `openspec/project.md` when absent. Rejected for now
— validation passes on the rendered tree alone in the pilot; revisit only if real
`openspec validate` runs on a bare legacy repo prove otherwise (covered by tasks' gate test).

**D5 — One setup-skill asset, installed to all three agents by the existing machinery.** New
`assets/skills/derive-spec-setup/SKILL.md`, appended to `installer.SKILLS`; registry and the
sha256 manifest already handle per-tool paths and format. The skill is procedural: doctor →
init → configure (defaults: `source_root` unset = the repo it runs in; `output_dir: docs`)
→ `graph`, each stage aborting flow on failure. It never hand-writes config or state.
Alternative considered: a `derive-spec setup` CLI verb doing the sequence itself. Rejected —
the point of a skill is that the agent explains and adapts (e.g., asks where the repo sits)
around deterministic commands; the sequence has exactly one new flag, not enough logic to
justify a verb.

**D6 — Archmap import is target-conditional, not auto-probed.** The skill runs
`archmap import` only when a target exists (`target_root` configured or a `--modulith`
checkout at hand); otherwise it records the step as skipped and proceeds to the scan.
Probing every repo for Modulith annotations was considered and rejected: in the intended
single-repo case the probe always fails, so a conditional rule is cheaper and the recorded
skip keeps the flow legible.

**D7 — Compatibility and staleness (repo rule).** With `output_dir` unset, every path is
unchanged — including the existing split pilot workspace (its renders stay target-side) —
covered by parity tests that diff render paths before/after. Stale detection: if a user
later changes `output_dir`, previously rendered trees remain at the old root by design
(render never deletes; the gate validates only what the just-run render wrote, which is the
existing no-vacuous-pass behavior). The tracker in change 2 will own any "which root is
current" bookkeeping. No ledger/bundle/index format changes, so no migration of existing
workspaces.

## Risks / Trade-offs

- [Single-repo repos vary: some legacy repos already have their own `docs/` or even an
  `openspec/` root] → `output_dir` is only a default the setup skill applies when the key is
  absent (spec: never clobber); conflicting existing content is the user's to reconcile,
  render never overwrites anything but its own change folders.
- [`openspec validate` on a bare legacy repo's `docs/` tree could surface project-metadata
  warnings the pilot never showed] → the gate task includes a real-CLI test on a synthetic
  bare repo; if metadata turns out to be required, D4's rejected scaffold alternative is the
  recorded fallback.
- [Two roots to keep straight (workspace state vs deliverables) could confuse agents]
  → `configure --json` prints both resolved roots, and the setup and status skills read that
  output; the README runbook names the split explicitly at the setup stage.
