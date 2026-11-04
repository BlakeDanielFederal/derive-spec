# extraction-tracker Specification

## Purpose
Estate-scoped coverage made derivable: one hand-edited tracker.toml names the legacy source, the feature slices and the exclusions, and every generated view answers what of that estate the pipeline has mined, confirmed, grouped, and proposed — across runs, never re-recorded by hand.

## Requirements

### Requirement: One hand-edited input
The tracker home SHALL be configured by a single hand-edited `tracker.toml`: the legacy source root, feature slices (name, area, selection globs over repo-relative paths), exclusions with reasons, and per-feature sign-offs. Every other tracker file is generated and SHALL carry a do-not-edit banner stamped with the command, the time, and the included-run ids.

#### Scenario: A generated view states its provenance
- **WHEN** `tracker build` writes STATUS.md
- **THEN** the file opens with a do-not-edit banner naming the command, the time, and the included-run ids

### Requirement: Init seeds and never clobbers
`tracker init` SHALL write the tracker home from a template and seed feature slices from the source's top-level directories; it SHALL keep an already-edited tracker.toml and report it kept, writing only missing generated files.

#### Scenario: Init seeds but never clobbers
- **WHEN** `tracker init` runs twice over a home whose tracker.toml was edited between runs
- **THEN** the edited toml is kept and the command reports it kept, writing only missing generated files

#### Scenario: Init without a topology seeds from the tree
- **WHEN** `tracker init` runs over a source with no topology.json
- **THEN** seeded features correspond to the top-level source directories, one per directory with a matching selection glob

### Requirement: Runs are discovered, not registered
`tracker build` SHALL discover included runs as directories under the tracker home's parent that contain `.derive-spec/state.json`, and SHALL read only: each run's shard list (`extract-rules.modules.json`), its confirmed rules (`rules_result.json`), its groups (`GROUPINGS.json`), and its change gates (state.json). A run whose system differs from the tracker's source name, or whose state is unreadable, SHALL be reported as a health warning and skipped, never crash the build.

#### Scenario: A fresh run appears without toml edits
- **WHEN** a new run directory completes beside the tracker home and `tracker build` runs
- **THEN** the new run's coverage is included with no tracker.toml change

### Requirement: The coverage ladder is derived from run state
For every inventory item the build SHALL derive a ladder rung deterministically: `discovered` (the source walk found it) → `mined` (some run's shard list contains it) → `confirmed` (some run's confirmed rules cite it) → `grouped` (its confirming rule belongs to a group) → `proposed` (its confirming rule belongs to a gate-passed change). Rungs SHALL be computed by joins, never re-recorded; per-item records SHALL carry the covering rule ids per rung and an extensible key set for later columns.

#### Scenario: A file climbs the ladder across runs
- **WHEN** a file is mined by a first run and a later run confirms a rule citing it that lands in a gate-passed change
- **THEN** its rung is `proposed` and its record names the covering rule id

#### Scenario: A mined file with no rules stays visible
- **WHEN** a file appeared in a run's shard list but no confirmed rule cites it
- **THEN** its rung is `mined` and the per-feature view lists it under coverage gaps

### Requirement: Generated views with provenance
`tracker build` SHALL write, under the tracker home: `STATUS.md` (per-feature ladder table with rule counts, the runs section, and the health section), one `features/<id>.md` per feature (per-item rung and covering rules), and `data/tracker.json` (sorted flat items, per-feature rollups, health records). Every generated file SHALL carry a do-not-edit banner stamped with the command, time, and included-run ids; a rebuild with no state change SHALL differ only in the banner stamp.

#### Scenario: A rebuild is stable
- **WHEN** `tracker build` runs twice with no run or source change
- **THEN** the generated views differ only in their timestamp stamps

### Requirement: The health lint
`tracker health` SHALL run the same build and report, as warnings that never abort: `W_TRACKER_UNASSIGNED` (item in no feature), `W_TRACKER_STALE_SELECTION` (a selection glob matching nothing), `W_TRACKER_STALE_EXCLUSION` (an exclusion matching nothing), and `W_TRACKER_SIGNOFF_STALE` (a feature signed off before the newest run that touches it). `tracker health` run alone SHALL exit 1 when any warning is reported, and `tracker build` SHALL include the warnings in STATUS.md while exiting 0.

#### Scenario: An exclusion rots
- **WHEN** an excluded directory was deleted from the source
- **THEN** `tracker health` reports `W_TRACKER_STALE_EXCLUSION` naming the glob, and the build still completes

### Requirement: CLI surface
The `ds2 tracker` command group SHALL expose `init`, `build`, and `health`, each with `--json` and exit codes 0/1/2 per the pipeline conventions (2 for setup errors such as a missing home or unparseable toml; 1 for health warnings in `health`; 0 otherwise). The default home SHALL be `./derived-specs/tracker`.

#### Scenario: A missing home is a setup error
- **WHEN** `tracker build` runs with no tracker home on disk
- **THEN** the command exits 2 with an `E_CONFIG` finding naming the expected home
