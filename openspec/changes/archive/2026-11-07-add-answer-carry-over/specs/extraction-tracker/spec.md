# Spec Delta

## ADDED Requirements

### Requirement: Runs can be retired by hand
A run directory named in tracker.toml's retired list SHALL still be discovered, SHALL be shown in the runs table as retired with its recorded reason, and SHALL contribute nothing to any rung, rollup, or reconciliation count.

#### Scenario: A superseded run leaves the ladder
- **WHEN** tracker.toml retires `run-a` with reason "superseded by run-b" and `run-a`'s port had verified a file that `run-b` only proposes
- **THEN** the file's rung is `proposed`, and the runs table lists `run-a` as retired with that reason

## MODIFIED Requirements

### Requirement: One hand-edited input
The tracker home SHALL be configured by a single hand-edited `tracker.toml`: the legacy source root, feature slices (name, area, selection globs over repo-relative paths), exclusions with reasons, per-feature sign-offs, and retired runs (run directory name with a reason). Every other tracker file is generated and SHALL carry a do-not-edit banner stamped with the command, the time, and the included-run ids.

#### Scenario: A generated view states its provenance
- **WHEN** `tracker build` writes STATUS.md
- **THEN** the file opens with a do-not-edit banner naming the command, the time, and the included-run ids

### Requirement: The health lint
`tracker health` SHALL run the same build and report, as warnings that never abort: `W_TRACKER_UNASSIGNED` (item in no feature), `W_TRACKER_STALE_SELECTION` (a selection glob matching nothing), `W_TRACKER_STALE_EXCLUSION` (an exclusion matching nothing), `W_TRACKER_SIGNOFF_STALE` (a feature signed off before the newest run that touches it), and `W_TRACKER_STALE_RETIRED` (a retired entry naming no discovered run). `tracker health` alone SHALL exit 1 when any warning is reported; `tracker build` SHALL include the warnings in STATUS.md while exiting 0.

#### Scenario: An exclusion rots
- **WHEN** an excluded directory was deleted from the source
- **THEN** `tracker health` reports `W_TRACKER_STALE_EXCLUSION` naming the glob, and the build still completes

#### Scenario: A retired entry outlives its run
- **WHEN** tracker.toml retires `run-a` and no directory `run-a` exists beside the tracker home
- **THEN** `tracker health` reports `W_TRACKER_STALE_RETIRED` naming `run-a`, and the build still completes

### Requirement: Rungs are joined, never recorded
Rungs SHALL be computed by joins on every build — never re-recorded by hand, never persisted between builds — and each item record SHALL carry the covering rule ids per rung, each qualified by the run it comes from as `<run-dir>:<key>`, plus an extensible key set for later columns keyed the same way, so that two runs' equal rule ids never merge.

#### Scenario: A file climbs the ladder across runs
- **WHEN** a file is mined by a first run and a later run confirms a rule citing it that lands in a gate-passed change
- **THEN** its rung is `proposed` and its record names the covering rule id qualified by the later run's directory

#### Scenario: Two runs' RULE-001 stay apart
- **WHEN** runs `run-a` and `run-b` of one estate each confirm a different rule with id RULE-001 citing the same file, and only run-a's has a disposition
- **THEN** the item's record lists `run-a:RULE-001` and `run-b:RULE-001` separately, and only `run-a:RULE-001` carries the disposition
