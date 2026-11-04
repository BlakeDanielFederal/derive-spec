# Spec Delta

## Purpose

Defines one fixed contract for inventory items — the coverage denominator — so the built-in
entry-point extraction and any project-plugged extractor for other rule homes (PL/SQL, Kettle,
Drools, batch) emit the same shape, and the tracker never cares where an item came from.

## ADDED Requirements

### Requirement: The inventory item contract
Every inventory item, from the built-in extraction or a project extractor, SHALL carry `id`,
`kind`, `file`, `line`, `name` and `feature-hint`, validated against the packaged inventory-item
schema. An item that fails validation SHALL be reported as a tracker finding naming the
offending extractor and field, and SHALL NOT abort the build.

#### Scenario: A malformed item is reported, not fatal
- **WHEN** a project extractor emits an item whose `file` is missing
- **THEN** `tracker build` reports the finding with the extractor's name and finishes, and the item is excluded from coverage

### Requirement: Entry points are extracted without project code
The built-in extractor SHALL emit one inventory item per entry point known to the index
(http, scheduled, batch job, event, database unit and the other indexed kinds), with the
entry point's id, kind, source file, line, symbol name and package/module as the feature hint.
No project code SHALL be required for these items.

#### Scenario: Built-in extraction from the index
- **WHEN** `tracker build` runs in a workspace whose index holds 13 entry points and no project extractor is installed
- **THEN** the inventory holds exactly those 13 items with their kinds and files

### Requirement: Projects plug in extractors for other rule homes
Modules dropped into the workspace's extractor directory (one Python file per rule home)
SHALL be discovered and run by the build, read-only against the configured source root, and
their items SHALL join the inventory. An extractor that raises SHALL be reported as a finding
and skipped, never a crash.

#### Scenario: A PL/SQL extractor joins the denominator
- **WHEN** the workspace has an extractor module that lists stored procedures from the legacy repo
- **THEN** `tracker build` reports items of the extractor's kind alongside the entry-point items, and the dashboard counts them in scope

#### Scenario: A broken extractor does not break the build
- **WHEN** an extractor module raises during the build
- **THEN** the build reports the failure with the module's name and exits 1 with findings, having produced the rest of the inventory

### Requirement: Item ids are stable across builds
An item's `id` SHALL be derived only from its kind, file, line and name, so the same source
state produces the same ids on every build and across projects.

#### Scenario: Rebuild after unrelated work
- **WHEN** statements are drafted and `tracker build` runs again with the source unchanged
- **THEN** every item's id is identical to the previous build's