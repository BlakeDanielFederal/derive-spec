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
File-level joins SHALL be exact and one-directional: mined = the path is in a run's shard list or in its checkpoint's mined list; sighted = a pending candidate's citation path equals the item path; confirmed = a confirmed rule's citation path equals the item path; grouped, proposed, and verified join through the rule id recorded on the item. No join SHALL depend on text similarity, and a citation naming no inventory item SHALL be reported under coverage anomalies, not silently counted.

#### Scenario: A citation outside the inventory is flagged
- **WHEN** a run's confirmed rule cites a file the walk does not discover
- **THEN** the build reports the citation under coverage anomalies and the cited path gains no item

#### Scenario: A lens-mode run reaches mined
- **WHEN** a run has no shard list file but its checkpoint's mined list names every file of the estate
- **THEN** every inventory item is at least `mined` after the first build

### Requirement: A partial catalog contributes no rule ids
While a run's catalog is a mid-run checkpoint, its rules SHALL advance items by file-level joins only (mined, sighted, confirmed) and SHALL record no rule id on any item, so nothing downstream keys on an id that does not exist yet.

#### Scenario: A partial catalog joins without ids
- **WHEN** a run's catalog is `partial: true` and a confirmed rule in it cites an inventory file
- **THEN** the item's rung is `confirmed` and its covering-rule list stays empty until the catalog completes
