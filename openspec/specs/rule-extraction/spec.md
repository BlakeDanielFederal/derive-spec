# rule-extraction Specification

## Purpose
Governs the rule catalog the extract stage builds: which rules end up confirmed after
duplicates are merged, which citations are accepted, how the legacy source is fingerprinted,
and how the stage's call and cost totals are counted across resumes.

## Requirements

### Requirement: Merged duplicates leave the confirmed list
When consolidation merges duplicate rules into a kept rule, each merged rule SHALL be removed from the confirmed rules and listed only among the folded rules. It SHALL receive no `RULE-NNN` id, P0-panel call, data-objects entry, group, or requirement of its own.

#### Scenario: One duplicate folded into another
- **WHEN** thirteen rules are confirmed and consolidation returns `{"groups": [{"keep": 1, "merge": [2]}]}`
- **THEN** `analysis/rules_result.json` lists twelve confirmed rules and one folded rule, and BUSINESS_RULES.md has twelve `### RULE-NNN:` cards, none for the folded rule

#### Scenario: A folded P0 rule
- **WHEN** a P0 rule is folded into another P0 rule
- **THEN** the P0 panel judges only the kept rule

### Requirement: Citations accept any repository path
A rule citation SHALL be accepted as `<path>:<start>` or `<path>:<start>-<end>` for any path the sharder would mine, including paths with spaces, parentheses, or commas. The path SHALL be everything before the last line range.

#### Scenario: A path with spaces and parentheses
- **WHEN** an extractor cites `Order Entry/Pricing (v2).bas:3-9` for a file the shard lists
- **THEN** the rule validates on the first attempt, and BUSINESS_RULES.md shows that citation

### Requirement: The source fingerprint is order-independent
The recorded source fingerprint SHALL depend only on the mined files' relative paths, sizes, and contents, not on the order in which the filesystem lists directories.

#### Scenario: The same tree listed in another order
- **WHEN** two copies of one tree differ only in the order their directories are listed
- **THEN** both runs record the same `sourceSnapshot.manifestSha`

### Requirement: The run-start fingerprint is kept
The source fingerprint recorded when a run starts SHALL stay its fingerprint. Every later extract invocation over the run SHALL compare the current tree with that fingerprint and warn `W_SOURCE_CHANGED` while the two differ.

#### Scenario: Two resumes after the source changed
- **WHEN** the source changes after a run starts and `ds2 extract <src> --output <out> --resume` runs twice
- **THEN** both invocations warn `W_SOURCE_CHANGED`, and `state.json` keeps the run-start `manifestSha`

### Requirement: Run totals include replayed calls
The extract stage's call and cost totals, in its checkpoints, its final catalog, and the stage summary, SHALL count every call of the run: those made by this invocation and those replayed from the journal.

#### Scenario: Totals after an outage and a resume
- **WHEN** a run makes 8 calls, halts on an outage, and `ds2 resume <out>` makes 2 more
- **THEN** the final catalog's `progress.calls` is 10 and its cost is the sum of all 10 journaled results
