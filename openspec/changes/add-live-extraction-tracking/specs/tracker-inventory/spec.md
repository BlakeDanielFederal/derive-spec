# Spec Delta

## Purpose

The tracker's denominator and its joins: one vendored walk, one item contract, and joins
that stay exact as the catalog grows under them — a partial catalog moves files up the
ladder but never lends them a rule id.

## MODIFIED Requirements

### Requirement: Coverage joins are mechanical
File-level joins SHALL be exact and one-directional: mined = the path is in a run's shard list or in its checkpoint's mined list; sighted = a pending candidate's citation path equals the item path; confirmed = a confirmed rule's citation path equals the item path; grouped, proposed, and verified join through the rule id recorded on the item. A partial catalog SHALL contribute file-level rungs only, never rule ids. No join SHALL depend on text similarity, and a citation naming no inventory item SHALL be reported under coverage anomalies, not silently counted.

#### Scenario: A citation outside the inventory is flagged
- **WHEN** a run's confirmed rule cites a file the walk does not discover
- **THEN** the build reports the citation under coverage anomalies and the cited path gains no item

#### Scenario: A partial catalog joins without ids
- **WHEN** a run's catalog is `partial: true` and a confirmed rule in it cites an inventory file
- **THEN** the item's rung is `confirmed` and its covering-rule list stays empty until the catalog completes

#### Scenario: A lens-mode run reaches mined
- **WHEN** a run has no shard list file but its checkpoint's mined list names every file of the estate
- **THEN** every inventory item is at least `mined` after the first build
