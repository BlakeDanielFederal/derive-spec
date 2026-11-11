# extraction-tracker Specification

## Purpose
Estate-scoped coverage made derivable: one hand-edited tracker.toml names the legacy source, the feature slices and the exclusions, and every generated view answers what of that estate the pipeline has mined, confirmed, grouped, and proposed — across runs, never re-recorded by hand.

## Requirements

### Requirement: One hand-edited input
The tracker home SHALL be configured by a single hand-edited `tracker.toml`: the legacy source root, feature slices (name, area, selection globs over repo-relative paths), exclusions with reasons, per-feature sign-offs, and retired runs (run directory name with a reason). Every other tracker file is generated and SHALL carry a do-not-edit banner stamped with the command, the time, and the included-run ids.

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
`tracker build` SHALL discover included runs as directories under the tracker home's parent that contain `.derive-spec/state.json`, reading only each run's shard list, its catalog (partial or complete, with its progress block), its groups, its change gates, its disposition and parity stores, and the newest journaled call. A run whose system differs from the tracker's source name, or whose state is unreadable, SHALL be reported as a health warning and skipped, never crash the build.

#### Scenario: A fresh run appears without toml edits
- **WHEN** a new run directory completes beside the tracker home and `tracker build` runs
- **THEN** the new run's coverage is included with no tracker.toml change

#### Scenario: A running run is included
- **WHEN** a run directory holds `state.json` and a partial checkpoint but no `GROUPINGS.json`
- **THEN** the run is included, its items reach `mined`, `sighted`, or `confirmed` from the checkpoint, and no rule id is recorded on any item

### Requirement: The coverage ladder is derived from run state
For every inventory item the build SHALL derive one rung: `discovered` → `mined` (a shard list or checkpoint mined list names it) → `sighted` (a candidate awaiting its referee cites it) → `confirmed` (a confirmed rule cites it) → `grouped` (its confirming rule is in a group) → `proposed` (that rule is in a gate-passed change) → `verified` (every such rule has a current parity verdict of `same`, `meets`, or `expected_diff`). A rung is the surviving state: a refuted sighting drops back.

#### Scenario: A mined file with no rules stays visible
- **WHEN** a file appeared in a run's shard list but no confirmed rule cites it
- **THEN** its rung is `mined` and the per-feature view lists it under coverage gaps

#### Scenario: A sighting climbs and can fall back
- **WHEN** a checkpoint lists a candidate citing a file and a later checkpoint shows the referee refuted it
- **THEN** the file's rung is `sighted` after the first build and `mined` after the second

#### Scenario: Parity verifies a file
- **WHEN** every confirming rule of a `proposed` file carries a `same`, `meets`, or `expected_diff` verdict
- **THEN** its rung is `verified`; a `failed` verdict leaves it `proposed` and the feature page lists the rule under parity failures

#### Scenario: A stale verdict does not verify
- **WHEN** a `verified` file's only rule has its scenario corrected in a handed-off target after its verdict was recorded
- **THEN** the next build puts the file at `proposed`

### Requirement: Rungs are joined, never recorded
Rungs SHALL be computed by joins on every build — never re-recorded by hand, never persisted between builds — and each item record SHALL carry the covering rule ids per rung, each qualified by the run it comes from as `<run-dir>:<key>`, plus an extensible key set for later columns keyed the same way, so that two runs' equal rule ids never merge.

#### Scenario: A file climbs the ladder across runs
- **WHEN** a file is mined by a first run and a later run confirms a rule citing it that lands in a gate-passed change
- **THEN** its rung is `proposed` and its record names the covering rule id qualified by the later run's directory

#### Scenario: Two runs' RULE-001 stay apart
- **WHEN** runs `run-a` and `run-b` of one estate each confirm a different rule with id RULE-001 citing the same file, and only run-a's has a disposition
- **THEN** the item's record lists `run-a:RULE-001` and `run-b:RULE-001` separately, and only `run-a:RULE-001` carries the disposition

### Requirement: Generated views with provenance
`tracker build` SHALL write, under the tracker home: `STATUS.md` (the per-feature ladder table over all seven rungs with rule counts, the live-runs section, the runs section, and the health section), one `features/<id>.md` per feature (per-item rung, covering rules, parity failures), and `data/tracker.json` (sorted items, rollups, per-run progress, health). Every file SHALL carry the do-not-edit banner; a rebuild with no state change SHALL differ only in the stamp.

#### Scenario: A rebuild is stable
- **WHEN** `tracker build` runs twice with no run or source change
- **THEN** the generated views differ only in their timestamp stamps

### Requirement: The live-runs section
STATUS.md and `data/tracker.json` SHALL carry, per included run, its stage statuses, phase, round, shards done and total, candidate, confirmed, rejected and unverified counts, P0 judged and total, calls, cost, the checkpoint's updated-at time, and the newest journaled call with whether its result has landed.

#### Scenario: The live section follows the checkpoint
- **WHEN** a run's checkpoint advances from `refereeing` to `p0-panel` with three more confirmed rules
- **THEN** the next build's live-runs section shows phase `p0-panel`, the new confirmed count, and the checkpoint's updated-at time

### Requirement: The health lint
`tracker health` SHALL run the same build and warn, never aborting: `W_TRACKER_UNASSIGNED` (an item in no feature), `W_TRACKER_STALE_SELECTION` (a selection glob matching nothing), `W_TRACKER_STALE_EXCLUSION` (an exclusion matching nothing), `W_TRACKER_SIGNOFF_STALE` (a sign-off older than the feature's newest run), and `W_TRACKER_STALE_RETIRED` (a retired entry naming no run). `tracker health` SHALL exit 1 on any warning; `tracker build` SHALL show them in STATUS.md and exit 0.

#### Scenario: An exclusion rots
- **WHEN** an excluded directory was deleted from the source
- **THEN** `tracker health` reports `W_TRACKER_STALE_EXCLUSION` naming the glob, and the build still completes

#### Scenario: A retired entry outlives its run
- **WHEN** tracker.toml retires `run-a` and no directory `run-a` exists beside the tracker home
- **THEN** `tracker health` reports `W_TRACKER_STALE_RETIRED` naming `run-a`, and the build still completes

### Requirement: The stall lint
The build SHALL report `W_TRACKER_RUN_STALLED`, as a warning that never aborts, for a run whose stages are not all done, none of whose stages has failed, and whose newest checkpoint or state write is older than the stall threshold (default 15 minutes, `--stall-minutes`); the warning SHALL name the run, the age, and the stage still open.

#### Scenario: A run goes quiet
- **WHEN** a run's extract stage is not done and its newest checkpoint is 40 minutes old with the default threshold
- **THEN** `tracker health` reports `W_TRACKER_RUN_STALLED` naming the run and the age, and `tracker build` still exits 0

#### Scenario: A failed stage is not a stall
- **WHEN** a run's extract stage is recorded `failed` and its newest state write is two hours old
- **THEN** no `W_TRACKER_RUN_STALLED` names that run, and STATUS.md shows its extract stage as failed

### Requirement: CLI surface
The `ds2 tracker` command group SHALL expose `init`, `build`, `health`, and `watch`, each with `--json` and exit codes 0/1/2 per the pipeline conventions (2 for setup errors such as a missing home or unparseable toml; 1 for health warnings in `health`; 0 otherwise). `watch` SHALL take `--interval` (seconds, default 5), `--stall-minutes` (default 15), `--once`, and `--until-done`. The default home SHALL be `./derived-specs/tracker`.

#### Scenario: A missing home is a setup error
- **WHEN** `tracker build` runs with no tracker home on disk
- **THEN** the command exits 2 with an `E_CONFIG` finding naming the expected home

#### Scenario: Watch over a missing home is the same setup error
- **WHEN** `tracker watch` runs with no tracker home on disk
- **THEN** the command exits 2 with the same `E_CONFIG` finding before any polling starts

### Requirement: The watch loop rebuilds on change
`tracker watch` SHALL poll the signal files of every discovered run (catalog, groupings, state, journal, disposition, carry, and parity stores, handoff record, and the linked target's port change files) by modification time and size at the configured interval, rebuild on any change or newly discovered run, write a generated view only when its content differs beyond the banner stamp, print one delta line per rebuild naming the changed counts, and make no runner call.

#### Scenario: Unchanged state writes nothing
- **WHEN** a poll finds no signal file changed since the last rebuild
- **THEN** no view is rewritten and no delta line is printed

#### Scenario: A checkpoint advances the views
- **WHEN** the run writes a checkpoint with three newly confirmed rules citing files of one feature
- **THEN** the next poll rebuilds, rewrites only the changed views, and prints a delta line naming the feature and `+3 confirmed`

#### Scenario: A target edit advances the views
- **WHEN** the operator deletes a requirement and its acceptance entry in a linked target's port change
- **THEN** the next poll rebuilds and prints a delta line naming `+1 refuted`

#### Scenario: A carry changes the calls column
- **WHEN** `packet build --carry-from` writes `.derive-spec/carry.json` into a quiet run
- **THEN** the next poll rebuilds, and the run's Calls column matches what `tracker build` shows

### Requirement: Watch exits deterministically
`tracker watch` SHALL exit 0 on interrupt, after a single pass with `--once`, and — with `--until-done` — after a final rebuild once every included run's propose stage is done or one of its stages has failed; it SHALL never exit on a transient read error of a run file, which it reports as a health warning and retries at the next poll.

#### Scenario: Watch ends when the runs do
- **WHEN** `tracker watch --until-done` observes every included run's propose stage reach `done`
- **THEN** it performs a final rebuild and exits 0

#### Scenario: A torn read does not end the watch
- **WHEN** a poll reads a run file mid-write and it fails to parse
- **THEN** the pass reports `W_TRACKER_RUN_SKIPPED` for that run, keeps the previous views, and the next poll retries

#### Scenario: A failed run does not hold the watch open
- **WHEN** `tracker watch --until-done` observes one run's propose stage reach `done` and the other run's extract stage recorded `failed`
- **THEN** it performs a final rebuild and exits 0

#### Scenario: A torn multi-byte character
- **WHEN** a poll reads `journal.jsonl` while an append has written only part of a multi-byte character
- **THEN** the pass does not exit, and the next poll reads the completed line

### Requirement: Handed-off runs climb on reconciled keys
For a run with a handoff record, `proposed` and `verified` SHALL be joined over the reconciled keys: refuted keys stop covering their files, added keys cover the files their resolved citations name, and each item SHALL record its covering keys' trust tiers (`verified`, `resolved`, `asserted`).

#### Scenario: A refuted rule drops its file back
- **WHEN** a file's only covering rule is classified `refuted` in the linked target
- **THEN** the next build puts the file at `mined` and its record names the refuted key

#### Scenario: An added rule covers its cited file
- **WHEN** an added key with tier `resolved` cites a file no derived rule covers, inside a gate-passed exported change
- **THEN** the file's rung is `proposed` and its record carries the key with tier `resolved`

### Requirement: The views carry reconciliation counts
STATUS.md and `data/tracker.json` SHALL carry, per handed-off run, the counts of keys classified `untouched`, `correction`, `deviation`, `evidence-only`, `omitted`, `refuted`, and `added`, and the number of its port changes archived in the target.

#### Scenario: The counts show extraction precision
- **WHEN** a handed-off run has 40 derived keys of which 3 were corrected and 2 refuted, and 1 key was added
- **THEN** its STATUS.md row shows 35 untouched, 3 correction, 2 refuted, and 1 added

### Requirement: Runs can be retired by hand
A run directory named in tracker.toml's retired list SHALL still be discovered, SHALL be shown in the runs table as retired with its recorded reason, and SHALL contribute nothing to any rung, rollup, or reconciliation count.

#### Scenario: A superseded run leaves the ladder
- **WHEN** tracker.toml retires `run-a` with reason "superseded by run-b" and `run-a`'s port had verified a file that `run-b` only proposes
- **THEN** the file's rung is `proposed`, and the runs table lists `run-a` as retired with that reason

### Requirement: A file that stays unreadable does not freeze the views
When a run file fails to read on consecutive polls while its modification time and size stay the same, `tracker watch` SHALL treat the failure as lasting: it SHALL rebuild the views with that run reported as `W_TRACKER_RUN_SKIPPED`, instead of keeping the previous views. Other runs SHALL advance as usual.

#### Scenario: A catalog that fails its schema
- **WHEN** one sibling run's `rules_result.json` parses as JSON but fails the catalog shape, and stays unchanged for three polls
- **THEN** watch rewrites STATUS.md with that run reported `W_TRACKER_RUN_SKIPPED`, and the other runs' rows reflect their latest state

### Requirement: Feature pages are unique and current
Every feature SHALL get its own `features/<id>.md`, with ids made unique when two feature names reduce to the same slug. A build SHALL remove each page under `features/` that carries the tracker's banner and names a feature tracker.toml no longer defines.

#### Scenario: Two names, one slug
- **WHEN** tracker.toml defines features `Auth API` and `auth_api`
- **THEN** the build writes two distinct feature pages, one per feature

#### Scenario: A removed feature
- **WHEN** feature `billing` is removed from tracker.toml and the tracker builds again
- **THEN** `features/billing.md` no longer exists

### Requirement: Health flags merged duplicates still confirmed
`tracker health` and `tracker build` SHALL warn `W_CATALOG_FOLDED_CONFIRMED`, naming the run and the count, for an included run whose catalog lists a rule as both folded and confirmed. The warning SHALL never abort the build.

#### Scenario: A run extracted before the fix
- **WHEN** an included run's catalog has 20 folded rules that are also confirmed
- **THEN** `tracker health` reports `W_CATALOG_FOLDED_CONFIRMED` naming that run and 20, and exits 1

### Requirement: Watch rebuilds when a run turns stalled
`tracker watch` SHALL also rebuild, with no signal file changed, when an unfinished run's newest checkpoint or state write becomes older than the stall threshold, so its views report `W_TRACKER_RUN_STALLED` as `tracker build` would at that moment.

#### Scenario: A quiet run turns stalled
- **WHEN** `tracker watch --stall-minutes 15` polls a live run whose newest write becomes 16 minutes old with no file changed
- **THEN** the next poll rebuilds, and STATUS.md reports `W_TRACKER_RUN_STALLED` for that run

### Requirement: The views carry legacy evidence and open sites
STATUS.md's feature table SHALL gain two columns after Parity: Witnessed, the feature's rules with current `legacy` evidence `holds` over its rules with an act, and Sites, the feature's open decision sites over its sites. A feature with no acts SHALL show `-` under Witnessed and one with no inventory `-` under Sites. The seven rungs SHALL stay as they are.

#### Scenario: A feature with evidence
- **WHEN** a feature's files are cited by 10 rules, 8 with acts, 6 of those with current `holds`, and hold 40 sites of which 5 are open
- **THEN** its STATUS.md row reads `6/8` under Witnessed and `5/40` under Sites

#### Scenario: A home without acts or inventories
- **WHEN** no discovered run has an acts store or a site inventory
- **THEN** every row reads `-` in both columns and every rung count equals the one built before this change

### Requirement: Feature pages list flagged rules and open sites
A feature page SHALL list each of the feature's rules whose current evidence is `contradicts`, `broken`, `missed` or `survived`, with the run-qualified rule id and the result, and the open decision sites of the feature's files with id and source line.

#### Scenario: A contradicted rule is on its feature page
- **WHEN** `run-a:RULE-018` has current `legacy` evidence `contradicts` and cites a file of feature `accounts`
- **THEN** the `accounts` page lists `run-a:RULE-018` with `contradicts`

### Requirement: Watch rebuilds on evidence and site changes
`ds2 tracker watch` SHALL treat each run's acts store, evidence store, site inventory and site dispositions as signal files, and its delta line SHALL name a change in witnessed rules or open sites.

#### Scenario: A recorded evidence run rebuilds the views
- **WHEN** `ds2 acts record` appends entries to a run's evidence store between two polls
- **THEN** the next poll rebuilds the views and prints a delta naming the run and its witnessed count
