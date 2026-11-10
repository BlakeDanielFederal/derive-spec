# run-report Specification

## Purpose
Governs PIPELINE_REPORT.md, the human-readable record of a run. Whether it is written at the end
of a run or re-rendered later, it shows the run's real findings, totals, coverage gaps, and target
inputs.

## Requirements

### Requirement: The report keeps the run's findings
PIPELINE_REPORT.md SHALL list the findings recorded by the run's stage invocations and the run's total runner calls. This SHALL hold whether the report is written at the end of a run or re-rendered by `ds2 report` or by a resume over a finished run. It SHALL say the run was clean only when no invocation recorded a finding.

#### Scenario: Re-rendering a run with a failed gate
- **WHEN** a run ended with a gate-failed change and `E_GATE_FAILED`, and `ds2 report <out>` runs
- **THEN** PIPELINE_REPORT.md lists `E_GATE_FAILED`, shows the run's call total, and does not contain `the run was clean`

### Requirement: Every coverage gap is shown
The report's coverage-gap line SHALL appear whenever the catalog records any gap: skipped or failed modules, dropped modules, skipped phases, or P0 rules the panel did not judge.

#### Scenario: Only the P0 judges failed
- **WHEN** a catalog's only gap is two rules in `coverage.p0Unjudged`
- **THEN** PIPELINE_REPORT.md shows the coverage-gap line naming both rules

### Requirement: The target line names what was given
The report's target line SHALL name the target stack and state that a target architecture document was given whenever either was recorded. It SHALL say the setup package stays target-agnostic only when neither was recorded.

#### Scenario: Architecture without a stack
- **WHEN** a run was given only `--target-architecture arch.md`
- **THEN** the report's target line states that an architecture document was given and does not say `not specified`

### Requirement: The report shows cost by template

PIPELINE_REPORT.md and the `ds2 status` payload SHALL show, per call template, the calls made, the calls replayed from the journal, the calls that needed a repair, and the cost, read from the journal's result records joined to their call records. A template with no journaled call SHALL not appear.

#### Scenario: A finished stub run
- **WHEN** `ds2 report <out>` runs over a stub-driven run
- **THEN** the report's extraction section lists each template used with its call count, `0` repaired, and a cost of `$0.00`

#### Scenario: Costs sum per template
- **WHEN** a journal holds two `p0_fidelity` results costing `0.18` and `0.20`, one repaired
- **THEN** the status payload's `costByTemplate` entry for `p0_fidelity` reads `calls: 2, repaired: 1, costUsd: 0.38`

### Requirement: The report shows acts and legacy evidence
When the run has an acts store, PIPELINE_REPORT.md SHALL hold a `## Legacy evidence` section with the counts of drafted, hand and missing acts, the current `legacy`, `coverage` and `mutation` results by word, and one line per rule whose current evidence is `contradicts`, `broken`, `missed` or `survived`. The `ds2 status` payload SHALL carry the same counts under `acts`. A run with no acts store SHALL get neither.

#### Scenario: A contradiction is in the report
- **WHEN** RULE-018's current `legacy` evidence is `contradicts` and `ds2 report <out>` runs
- **THEN** the `## Legacy evidence` section lists RULE-018 with `contradicts` and counts it under legacy results

#### Scenario: A run without acts is unchanged
- **WHEN** `ds2 report <out>` runs over a run with no `analysis/acts.json`
- **THEN** the report holds no `## Legacy evidence` heading and the status payload has no `acts` key

### Requirement: The report shows decision sites
When the run has a site inventory, PIPELINE_REPORT.md SHALL hold a `## Decision sites` section with the totals of cited, not-a-rule and open sites, the uninventoried file count, and the five files with the most open sites. The `ds2 status` payload SHALL carry the totals under `sites`. A run with no inventory SHALL get neither.

#### Scenario: Open sites are summarized
- **WHEN** the inventory holds 120 sites of which 20 are open, 12 of them in `conduit/articles/serializers.py`
- **THEN** the `## Decision sites` section reads 20 open of 120 and lists `conduit/articles/serializers.py` first with 12
