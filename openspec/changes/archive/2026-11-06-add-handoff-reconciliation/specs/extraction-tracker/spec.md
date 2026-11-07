# Spec Delta

## MODIFIED Requirements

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

### Requirement: The watch loop rebuilds on change
`tracker watch` SHALL poll the signal files of every discovered run (catalog, groupings, state, journal, disposition and parity stores, handoff record, and the linked target's port change files) by modification time and size at the configured interval, rebuild on any change or newly discovered run, write a generated view only when its content differs beyond the banner stamp, print one delta line per rebuild naming the changed counts, and make no runner call.

#### Scenario: Unchanged state writes nothing
- **WHEN** a poll finds no signal file changed since the last rebuild
- **THEN** no view is rewritten and no delta line is printed

#### Scenario: A checkpoint advances the views
- **WHEN** the run writes a checkpoint with three newly confirmed rules citing files of one feature
- **THEN** the next poll rebuilds, rewrites only the changed views, and prints a delta line naming the feature and `+3 confirmed`

#### Scenario: A target edit advances the views
- **WHEN** the operator deletes a requirement and its acceptance entry in a linked target's port change
- **THEN** the next poll rebuilds and prints a delta line naming `+1 refuted`

## ADDED Requirements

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
