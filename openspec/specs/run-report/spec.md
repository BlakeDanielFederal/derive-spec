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
