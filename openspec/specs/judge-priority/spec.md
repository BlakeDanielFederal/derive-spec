# judge-priority Specification

## Purpose

Let the local judge rate how much each statement matters (P0 / P1 / P2) from the requirement text alone. Its rating can back-fill statements drafted before priority existed. It counts only once a person has measured it and switched it on.

## Requirements

### Requirement: The judge asks a priority question
`derive-spec judge` SHALL ask a third, text-only question per statement, whose state is the requirement text only, and whose choice is `P0`, `P1` or `P2`. Each choice's criteria SHALL list up to three example requirements: first from statements a person rated with `review set --priority`, newest first and never the statement itself, then from packaged defaults. The answer SHALL be recorded on the ledger entry as the judge's priority, with model, choice, confidence and time, and SHALL never change the statement's status. `judge --priority-only` SHALL ask only this question, for live statements that have no judge priority.

#### Scenario: Back-fill
- **WHEN** `judge --priority-only` runs on a package of unrated statements
- **THEN** each live statement gets a judge priority, and its status and drafted priority are unchanged

#### Scenario: Revision
- **WHEN** a statement with a judge priority is revised
- **THEN** its judge priority is cleared, with the other judge results

### Requirement: The priority question is measured before it counts
`judge --eval --question priority` SHALL score the priority question against people's ratings (`review set --priority`), plus an optional `--labels` file of id-to-priority pairs, which wins. It SHALL use leave-one-out examples, write nothing, and report accuracy, per-choice counts and a confusion table. `--question quality` SHALL keep today's quality evaluation, and SHALL be the default.

#### Scenario: Measurement
- **WHEN** ten statements carry a person's priority and `judge --eval --question priority --json` runs
- **THEN** it reports the accuracy over those ten and the ledger is unchanged

### Requirement: The judge's rating counts only when switched on
When `derive-spec.yaml` sets `judge_priority_counts: true`, a statement with neither a person's nor a drafted priority SHALL read the judge's priority, with source `judge`, everywhere priority is reported. A drafted or person's priority SHALL always win over the judge's. When the setting is absent or false, the judge's priority SHALL be reported as the judge's suggestion only, and SHALL NOT change any statement's priority.

#### Scenario: Default off
- **WHEN** an unrated statement has a judge priority of `P0` and the setting is absent
- **THEN** `review list`, `metrics` and `proposal check` still treat it as unrated

#### Scenario: Switched on
- **WHEN** the setting is `true`
- **THEN** that statement reads as `P0` with source `judge`, and appears in the Behavior Contract after a re-render

### Requirement: Disagreement goes to review
When a statement's drafted or person's priority differs from the judge's priority, `review list` SHALL list it at rank 1 at least, with the reason "priority disagreement", naming both values and the source of the non-judge value.

#### Scenario: Drafter and judge differ
- **WHEN** a statement was drafted as `P1` and the judge rates it `P0`
- **THEN** `review list` lists it with "priority disagreement: drafted P1, judge P0"