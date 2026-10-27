# Proposal

## Why

derive-spec has no first-run story: getting a project going means reading README's runbook
and wiring `init`, `configure`, `graph` by hand, and every artifact lands wherever the
pipeline stage happens to write it. A guided setup skill lowers the barrier for pointing the
tool at a legacy repo, and a configurable output directory makes the primary use case —
extract specs from a legacy repo into that same repo's `docs/` — work without a rewrite
target repo existing.

This is change 1 of 3 planned from the 2026-10-26 exploration; (2) the extraction tracker
and (3) disposition packets build on the output-directory semantics established here.

## What Changes

- New `output_dir` key in `derive-spec.yaml`: where proposal/report renders and rendered
  OpenSpec changes are rooted. Unset = today's behavior (workspace/target layout); set =
  paths anchor like `source_root`/`target_root` do, bad values are a usage error (exit 2),
  matching `p0_share_max`. Resolution order is flag > yaml > default, the existing
  `resolve_source`/`resolve_target` pattern.
- `configure` grows `--output-dir` (validated like the other path flags; stored as given).
- `render` roots the rendered OpenSpec tree under `output_dir` when set (single-repo mode:
  `docs/openspec/`); reports follow the same resolution. No **BREAKING** change: unset keeps
  current paths byte-for-byte.
- New installed skill `derive-spec-setup` (all three agents: Claude, Copilot, Codex): runs
  doctor, `init --tools`, `configure` with its two defaults (source repo = the repo it is
  running in; output dir = `docs/` there), and the entry-point scan, and detects the
  no-Modulith case so `archmap import` is skipped unless a target exists. Re-init stays
  manifest-safe (sha256).
- Single-repo docs mode becomes the documented primary flow; the split workspace/target
  layout remains fully supported and unchanged when configured.

## Capabilities

### New Capabilities

- `output-directory`: the `output_dir` configuration key, its validation and
  flag > yaml > default resolution, and which commands (render, proposals, reports) honor
  it when rooting their output trees.
- `project-setup`: the first-run skill's behavior contract — the ordered setup steps, the
  two defaults it configures, and how it decides whether archmap import applies.

### Modified Capabilities

<!-- None; existing statement-focused specs are untouched. The `source_root` default
     (workspace root) is existing behavior the new capability references, not changes. -->

## Impact

- `src/derive_spec/config.py` (new key + resolver), `cli.py` (`configure --output-dir`),
  `render/` and proposal/report path resolution.
- `src/derive_spec/integrations/`: new `assets/skills/derive-spec-setup/` (three agent
  flavors via the existing registry/installer); installer manifests regenerate on the next
  `init --force` in consumer repos — installed skills are affected additively only.
- README runbook gains the setup-skill stage; docs/architecture.md diagrams and the
  next-work list update.
- Out of scope (later changes): extraction tracker template/verbs/SDK (change 2),
  disposition packets and the dispositions store (change 3). No pipeline stage's logic
  (graph, assign, context, submit, judge, referee, review, handoff) changes — only where
  render/proposal output is rooted and a new skill asset.
- No JSON schema or finding-code changes; no change to ledger/bundle/index formats.
