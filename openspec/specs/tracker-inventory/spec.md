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
File-level joins SHALL be exact and one-directional: mined = the path appears in a run's shard
file list; confirmed = a confirmed rule's citation path equals the item path; grouped and
proposed join through the rule id recorded on the item. No join SHALL depend on text
similarity, and a citation that names no inventory item SHALL be reported in the build output
under coverage anomalies, not silently counted.

#### Scenario: A citation outside the inventory is flagged
- **WHEN** a run's confirmed rule cites a file the walk does not discover
- **THEN** the build reports the citation under coverage anomalies and the cited path gains no item
