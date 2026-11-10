# Spec Delta

## ADDED Requirements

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
