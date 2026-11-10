# tracker-inventory Specification

## Purpose
The tracker's denominator: every file in the legacy estate that could hold rules, discovered
by the same vendored source walk the extractor shards use — one walk, one item contract, so
coverage questions and extraction questions can never disagree about what exists.

## Requirements

### Requirement: The inventory reuses the sharder's walk
Inventory discovery SHALL use the vendored sharding walk (its `SOURCE_EXT` whitelist and
`SKIP_DIRS` exclusions), producing one item per source file: repo-relative `path`, `kind`
(language family from the extension), and `loc`. A file the sharder would never mine SHALL
not appear in the inventory, so the walk is the single source of truth for both.

#### Scenario: Vendored code stays out of the denominator
- **WHEN** the source contains files under `node_modules` and `target`
- **THEN** neither directory contributes inventory items, exactly as they contribute no shards

### Requirement: Selection is by glob over repo-relative paths
Feature selections and exclusions SHALL be globs matched against repo-relative paths (a plain
name also matching what lies beneath it), reusing the sharder's matcher. An item excluded from
the inventory SHALL be recorded as excluded with its reason, and SHALL not count as unassigned.

#### Scenario: An exclusion is visible, not silent
- **WHEN** a build runs over a source with one exclusion matching three files
- **THEN** those items appear in `data/tracker.json` with `excluded: true` and the recorded reason, and no unassigned warning names them

### Requirement: Coverage joins are mechanical
File-level joins SHALL be exact and one-directional: mined = the path is in a run's shard list or its checkpoint's mined list; sighted = a pending candidate cites the item path; confirmed = a confirmed rule cites the item path; grouped, proposed, and verified join through the item's run-qualified rule id. No join SHALL use text similarity, and a citation naming no inventory item SHALL be reported under coverage anomalies, not counted.

#### Scenario: A citation outside the inventory is flagged
- **WHEN** a run's confirmed rule cites a file the walk does not discover
- **THEN** the build reports the citation under coverage anomalies and the cited path gains no item

#### Scenario: A lens-mode run reaches mined
- **WHEN** a run has no shard list file but its checkpoint's mined list names every file of the estate
- **THEN** every inventory item is at least `mined` after the first build

#### Scenario: A verdict verifies only its own run's rule
- **WHEN** `run-a` has a passing current verdict for its RULE-001 and `run-b`'s different RULE-001 cites the same file without one
- **THEN** the file is not `verified`, because `run-b:RULE-001` has no verdict

### Requirement: A partial catalog contributes no rule ids
While a run's catalog is a mid-run checkpoint, its rules SHALL advance items by file-level joins only (mined, sighted, confirmed) and SHALL record no rule id on any item, so nothing downstream keys on an id that does not exist yet.

#### Scenario: A partial catalog joins without ids
- **WHEN** a run's catalog is `partial: true` and a confirmed rule in it cites an inventory file
- **THEN** the item's rung is `confirmed` and its covering-rule list stays empty until the catalog completes

### Requirement: Evidence and site joins are mechanical
Each item record SHALL carry, per run-qualified rule id `<run-dir>:<key>`, the rule's current `legacy`, `coverage` and `mutation` results, joined from that run's evidence store by the currency rule `ds2 acts status` uses. Stale evidence SHALL NOT be joined.

#### Scenario: Stale evidence is not witnessed
- **WHEN** a run's only evidence for RULE-018 was recorded for an act that has since been re-drafted
- **THEN** the item citing RULE-018 carries no `legacy` result for `<run-dir>:RULE-018`

### Requirement: Sites join across runs
Each item record SHALL carry its decision sites with their class, taken from the newest included run that has an inventory. A site SHALL be `cited` when a confirmed rule of any included run cites its line, else `not-a-rule` when any included run's dispositions cover it, else `open`.

#### Scenario: A site cited by a sibling run is not open
- **WHEN** `run-a`'s inventory lists a site that no rule of `run-a` cites and a confirmed rule of `run-b` cites its line
- **THEN** the item lists the site as `cited`

### Requirement: Unreadable evidence or sites skip only their columns
A run whose evidence store, site inventory or site dispositions cannot be read SHALL be reported once as `W_TRACKER_RUN_SKIPPED` naming the file, SHALL contribute nothing to the Witnessed or Sites columns, and SHALL keep contributing its rungs.

#### Scenario: A truncated evidence store
- **WHEN** a run's `evidence.json` holds half a JSON document
- **THEN** the build reports `W_TRACKER_RUN_SKIPPED` naming `evidence.json`, and the run's files keep the rungs they had
