# Spec Delta

## Purpose

Tracks business-rule coverage across the whole legacy repo as derive-spec works slice by slice
and file by file: one hand-edited input, a deterministic rollup over the pipeline's own state,
and generated views with health lint — so coverage is derived, never re-recorded by hand.

## ADDED Requirements

### Requirement: One hand-edited input
The tracker home SHALL hold exactly one file a person or agent edits — `tracker.toml` — with
the feature list (name, area, item selection), explicit exclusions with reasons, and
per-feature sign-offs. Every other file in the home SHALL be generated and carry a do-not-edit
banner naming the command that regenerates it.

#### Scenario: Editing the generated dashboard does not stick
- **WHEN** `STATUS.md` is edited by hand and `tracker build` runs
- **THEN** the edit is overwritten by the generated content with the banner restored

### Requirement: Init writes the template and seeds the features
`tracker init` SHALL write the tracker home from a template shipped inside the CLI, and SHALL
seed `tracker.toml`'s feature list from the architecture map's modules and feature packages.
It SHALL NOT replace an existing `tracker.toml`, and SHALL report what it wrote versus kept.

#### Scenario: Init in a mapped workspace
- **WHEN** `tracker init` runs in a workspace whose architecture map has six modules
- **THEN** `tracker.toml` names a feature per module and feature package, and the generated dashboard shows every entry point unassigned

#### Scenario: Init respects an edited input
- **WHEN** `tracker init` runs again after features were regrouped by hand
- **THEN** `tracker.toml` is kept as edited and the run reports nothing written to it

### Requirement: Build derives the coverage ladder from workspace state
`tracker build` SHALL compute, per inventory item, the deepest state the pipeline records:
`unassigned`, `assigned` (an assignment exists), `bundled` (a bundle record exists for the
item), `drafted` (a live statement cites it), `judged` (its live statements carry judge
verdicts), `reviewed` (a person marked its live statements accepted), `proposed` (its package
passes `proposal check`). Handoff and ratification SHALL be reported per package but not
counted as coverage states.

#### Scenario: The ladder from real state
- **WHEN** a package's statements are accepted, judged and review-marked accepted, and its plan passes `proposal check`
- **THEN** the build reports its entry points at `proposed`, and the dashboard's per-feature counts match the state files

### Requirement: Coverage joins statements to items two ways
Entry-point items SHALL join their statements via bundle provenance (the ledger's bundle
records name the entry point; statements name the bundle). All other items SHALL join by
cited evidence ranges overlapping the item's file and line range.

#### Scenario: Coverage by citation, not provenance
- **WHEN** a PL/SQL routine item's file and line range overlaps an accepted statement's cited evidence
- **THEN** the item reports at least `drafted` even though no bundle names it

### Requirement: Judged is suggested, reviewed is confirmed
Per-feature rollups SHALL report judged-only statements as **suggested** coverage and
person-accepted statements as **confirmed** coverage, mirroring the port tracker's trust
distinction, with the counts shown side by side.

#### Scenario: A half-reviewed feature
- **WHEN** a feature's ten covered items are judged but only four carry an accepted review mark
- **THEN** the feature's row shows four confirmed and six suggested

### Requirement: Generated views are deterministic and pinned
`tracker build` SHALL regenerate the dashboard (`STATUS.md`), one page per feature
(`features/<id>.md`), and `data/tracker.json` in sorted, deterministic order, each stamped with
the source commit, the workspace path and the build time. The data file's per-item records
SHALL leave room for later columns (dispositions, parity) without breaking readers.

#### Scenario: Rebuild produces a minimal diff
- **WHEN** `tracker build` runs twice with no state change between runs
- **THEN** only the build-time stamp differs between the generated files

### Requirement: Health lint flags the input's own staleness
`tracker build` SHALL run a health check over `tracker.toml` and the inventory, reporting
`W_TRACKER_*` warnings for: inventory items in no feature, feature selections that match no
item, exclusions naming items that no longer exist, and sign-offs on features whose coverage
changed since. Warnings SHALL NOT abort the build; `tracker health` SHALL run the same check
alone and exit 1 when it finds any.

#### Scenario: A feature points at moved code
- **WHEN** a feature selects a controller file that a legacy commit renamed
- **THEN** the build warns `W_TRACKER_STALE_SELECTION` naming the file, and still builds the rest

### Requirement: The tracker home follows the output resolution
The tracker home SHALL root at the resolved output directory like the other deliverables
(`extract-tracker/` beside `reports/`), and workspace state SHALL never be written into it
beyond the tracker's own generated files and `tracker.toml`.

#### Scenario: Tracker under docs
- **WHEN** `derive-spec.yaml` sets `output_dir: docs`
- **THEN** `tracker init` writes `docs/extract-tracker/` and no tracker file appears under `.derive-spec/`