# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: The stall lint
The build SHALL report `W_TRACKER_RUN_STALLED`, as a warning that never aborts, for a run whose stages are not all done, none of whose stages has failed, and whose newest checkpoint or state write is older than the stall threshold (default 15 minutes, `--stall-minutes`); the warning SHALL name the run, the age, and the stage still open.

#### Scenario: A run goes quiet
- **WHEN** a run's extract stage is not done and its newest checkpoint is 40 minutes old with the default threshold
- **THEN** `tracker health` reports `W_TRACKER_RUN_STALLED` naming the run and the age, and `tracker build` still exits 0

#### Scenario: A failed stage is not a stall
- **WHEN** a run's extract stage is recorded `failed` and its newest state write is two hours old
- **THEN** no `W_TRACKER_RUN_STALLED` names that run, and STATUS.md shows its extract stage as failed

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
