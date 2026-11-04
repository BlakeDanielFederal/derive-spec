# Design

## Context

The coverage-relevant state already exists in `.derive-spec/`: assignments (`symbol ->
{module, fp, by}`), ledger bundle records carrying `entry: {id, kind, symbol}` with statements
carrying `bundle_id`, judge verdicts and quality, review marks (`accepted`/`needs-edits`/
`rejected` with `by`/`at`), priorities and rule cards, and proposal plans per module/fp that
`proposal check` scores. Entry points of every indexed kind are listable via the index. Change
1 established the deliverables/state cut and the output resolution the tracker home joins.
The pattern to mirror is the ncr-port port tracker: one hand-edited `mapping.toml`, generated
`STATUS.md`/feature pages/`data/*.json` with do-not-edit banners and commit pinning, and a
mapping-health lint. See proposal.md — Why, for the hand-written-prose anti-pattern this
replaces.

## Goals / Non-Goals

**Goals:**
- Coverage is a pure function of existing pipeline state + one hand-edited input
- The same generated artifacts in every project (template shipped with the tool)
- A denominator beyond endpoints, via a fixed item contract projects can extend
- Extensible data columns so changes 3 and 4 add dispositions/parity without schema churn

**Non-Goals:**
- No interactive viewer in this change (md + json views; a viewer can consume `data/tracker.json`)
- No disposition, parity, or `depends_on` columns (changes 3 and 4)
- No new recording duty anywhere: agents never append to the tracker; `tracker.toml` is the
  only hand-edited file and it is config, not a log
- No changes to statement, bundle, or ledger formats

## Decisions

**D1 — `tracker.toml`, read with the standard library.** TOML matches the port-tracker heritage
(mapping.toml) and Python 3.11+ ships `tomllib` read support, so no dependency is added. The
file is hand-edited; the CLI only reads it. Alternative: YAML to match `derive-spec.yaml` —
rejected to keep the visual/structural analogy with the proven pattern obvious.

**D2 — The tracker home is a deliverable: `<output root>/extract-tracker/`.** It follows
`resolve_output` like the report writers (change 1's D2), sitting beside `reports/` and the
rendered `openspec/` tree; default (unset `output_dir`) is the workspace root. State never
appears in it. Alternative: under `.derive-spec/` — rejected: the tracker is exactly the
review-facing dashboard the deliverables cut exists for.

**D3 — The template ships inside the CLI.** The banner text, view layouts and tracker.toml
skeleton are embedded with the tool (like the packaged schemas), so every project gets the
same artifacts and a tool upgrade improves them. `tracker init` stamps the template;
`tracker build` regenerates views; neither touches an edited `tracker.toml` (report
written/kept, the installer's manifest discipline). Alternative: a template copied per
project — rejected: copies drift, which is precisely the from-scratch problem.

**D4 — Two join paths, both from existing records.** Entry-point items: ledger bundle records
carry `entry.id`; statements carry `bundle_id` — a three-hop join already fully recorded.
Non-endpoint items: accepted statements carry evidence ranges (file, start, end); an item
covers when ranges intersect in the same file. No new provenance fields are recorded. The
ladder takes an item's deepest state; a package's `proposal check` result (from the stored
plan + a fresh check run, read-only) sets `proposed`.

**D5 — `judged` = suggested, `reviewed` = confirmed.** The port tracker's distinction between
name-matched and behavior-checked transfers exactly: a judge verdict is machine confidence; a
person's `accepted` mark is confirmation. Both counts show per feature; neither hides the
other.

**D6 — `tracker init` seeds features from the architecture map, once.** The archmap's modules
and feature packages become the initial feature list (module as area, fp as feature, item
selection by package). Seeding happens only when the file is created; afterwards the toml is
the person's to regroup, and the health lint is what reconciles drift (W_TRACKER_*), not
re-seeding. In the two-repo canonical layout the archmap always exists; in a bootstrap
(docs-only) workspace init seeds from entry-point kinds instead.

**D7 — Project extractors are discovered, not registered.** `.derive-spec/extractors/*.py`,
each exposing `extract(source_root) -> items`; unknown modules are findings, not silent.
The item schema (packaged, versioned like the other schema contracts) is the whole contract.
Alternative: extractor declaration in `tracker.toml` — rejected: discovery keeps the plug-in
step to "drop a file in a directory", which agents do reliably.

**D8 — Item ids are `kind:file:line:name`.** Stable across builds and projects, greppable,
and collision-safe by construction (same file+line+name in two kinds are two items).
Alternative: hashes — rejected: ungreppable in health output and feature pages.

**D9 — Determinism and provenance.** Views sort by item id; `data/tracker.json` is one flat
list plus per-feature rollups; every generated file's banner carries the source commit, the
build command and the time, and `## Health` appears on the dashboard only when non-empty.
Rebuild-with-no-change differs only in the stamp (the port tracker's minimal-diff property).

**D10 — Extensible data columns.** Per-item records in `data/tracker.json` carry only what
this change computes, but consumers (the status skill, a future viewer, changes 3-4) read by
key, not by position: adding `disposition` or `parity` keys later breaks no reader. This is
recorded so the queued changes do not need a data-format change proposal.

**D11 — Compatibility and staleness (repo rule).** All additive: no existing command, file
format, or finding code changes; existing workspaces are unaffected until they run
`tracker init`. Stale state is surfaced three ways: the health lint (selections/exclusions
that no longer resolve after legacy code moves — the refresh interplay), the banner provenance
(a view is visibly from source commit X), and `written`/`kept` reporting on init.

## Risks / Trade-offs

- [Feature regrouping is hand work, and the archmap's grain may be wrong for review]
  → init seeds once and health flags drift; regrouping is editing one file, and features can
  select by any combination of package, file glob and kind
- [Citation-overlap can over-credit (a statement citing a whole file covers every item in it)]
  → overlap requires range intersection, and the per-feature pages list which statement covers
  each item, so over-credit is visible, not silent
- [Extractor code is arbitrary Python running against the legacy tree]
  → extractors run read-only by convention and are project-owned code like the parity
  adapters will be (change 4); the CLI treats their output as data, never instructions
- [The dashboard can mislead if `proposal check` results are stale]
  → `proposed` is computed from a fresh read-only check at build time, not a cached verdict

## Migration Plan

None required (D11). `derive-spec init --force` in consumer repos picks up the analyze-skill
text via the installer manifest.

## Open Questions

- Whether `tracker build` should also emit a compact `--json` summary for the status skill to
  read instead of `data/tracker.json` — settle at apply time when wiring the skill text.
- The bootstrap-workspace seeding rule (kind-grouped features when no archmap) may want tuning
  after the first real non-Modulith project uses it; tune then, not now.