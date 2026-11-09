# Spec Delta

## ADDED Requirements

### Requirement: The report shows cost by template
PIPELINE_REPORT.md and the `ds2 status` payload SHALL show, per call template, the calls made, the calls replayed from the journal, the calls that needed a repair, and the cost, read from the journal's result records joined to their call records. A template with no journaled call SHALL not appear.

#### Scenario: A finished stub run
- **WHEN** `ds2 report <out>` runs over a stub-driven run
- **THEN** the report's extraction section lists each template used with its call count, `0` repaired, and a cost of `$0.00`

#### Scenario: Costs sum per template
- **WHEN** a journal holds two `p0_fidelity` results costing `0.18` and `0.20`, one repaired
- **THEN** the status payload's `costByTemplate` entry for `p0_fidelity` reads `calls: 2, repaired: 1, costUsd: 0.38`
