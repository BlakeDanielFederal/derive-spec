# Spec Delta

## ADDED Requirements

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
