# statement-priority Specification

## Purpose
Mark how much each statement matters (P0 critical, P1 normal, P2 display or convenience), so that review, the proposal's Behavior Contract and later verification spend their effort on the requirements that must not break.

## Requirements

### Requirement: Drafts may declare priority
A draft SHALL accept an optional `priority` of `P0`, `P1` or `P2`. A `P0` draft SHALL also carry a non-empty `priority_reason`. Submit SHALL store both on the statement's ledger entry, and SHALL NOT write either into the SpecStatements document.

#### Scenario: Critical draft accepted
- **WHEN** a draft sets `priority` to `P0` with a `priority_reason`, and passes every other check
- **THEN** submit accepts it and the ledger entry records priority `P0` with that reason as drafted

#### Scenario: Critical draft without a reason
- **WHEN** a draft sets `priority` to `P0` with no `priority_reason`
- **THEN** submit rejects it with `E_SCHEMA` naming the missing reason

#### Scenario: Unknown value
- **WHEN** a draft sets `priority` to `P3`
- **THEN** submit rejects it with `E_SCHEMA`

#### Scenario: Statement document unchanged
- **WHEN** a draft with `priority` is accepted
- **THEN** the package's statements file holds no `priority` or `priority_reason` field and still validates against the SpecStatements schema

### Requirement: Missing priority is warned
Submit SHALL accept a draft that sets no priority and SHALL return the warning `W_PRIORITY_MISSING` for it, on `--dry-run` as well as on a real submit.

#### Scenario: Draft from an older skill
- **WHEN** a draft without `priority` passes every other check
- **THEN** submit accepts it with `W_PRIORITY_MISSING` among its warnings, and its priority reads as unrated

### Requirement: A person can set priority
`derive-spec review set <ID> --priority P0|P1|P2` SHALL record the person's priority with the review mark, using the `--note` text as its reason. That value SHALL take precedence over the drafted one wherever priority is reported. An unknown value SHALL be a usage error (exit 2) that changes nothing.

#### Scenario: Override
- **WHEN** a statement drafted as `P1` gets `review set CASE-013 --status accepted --by ana --priority P0 --note "moves a case's status"`
- **THEN** every report of its priority shows `P0`, set by review, with that note as its reason

#### Scenario: Bad value
- **WHEN** `review set` is given `--priority high`
- **THEN** it exits 2 naming the allowed values and the ledger is unchanged

### Requirement: A revision re-reads priority
A revision SHALL replace the drafted priority with the revising draft's value, or with none when the draft sets none. A person's priority SHALL be cleared together with the rest of the review mark, as a revision clears it today, and the revision's history entry SHALL name it.

#### Scenario: Revised without priority
- **WHEN** a `P0` statement is revised by a draft that sets no priority
- **THEN** the statement reads as unrated, the warning `W_PRIORITY_MISSING` is returned, and the earlier value is kept in the entry's versions

### Requirement: Review queue orders by priority within a rank
Within each review rank, `review list` SHALL order statements `P0` first, then `P1`, `P2`, and unrated last. The existing basis tiebreak and then the id SHALL decide ties between equal priority.

Each item's `priority` SHALL hold `P0`, `P1`, `P2` or `unrated`. The value that field held before this change, `high` for ranks 0 to 2 and `normal` otherwise, SHALL move to a new `urgency` field. The text output SHALL show both.

#### Scenario: Critical first
- **WHEN** a `P2` statement and a `P0` statement have the same judge verdict and quality label
- **THEN** the `P0` statement is listed first

#### Scenario: JSON item
- **WHEN** `review list --json` runs
- **THEN** each item has a `priority` of `P0`, `P1`, `P2` or `unrated`, and an `urgency` of `high` or `normal`

#### Scenario: Text line
- **WHEN** `review list` runs without `--json`
- **THEN** each line shows the item's urgency and its priority, for example `[high] [P0]`

### Requirement: Priority reaches facts, sidecar and metrics
Each statement's priority and its source (drafted or review) SHALL appear in `proposal facts` and in the traceability sidecar. `derive-spec metrics` SHALL count live statements per priority value, unrated included.

#### Scenario: Metrics
- **WHEN** `derive-spec metrics --json` runs on a package with two `P0` statements and one unrated statement
- **THEN** its `by_priority` reports `P0: 2` and `unrated: 1`

### Requirement: Existing ledgers keep working
A ledger entry with no priority SHALL read as unrated in every command that reports priority, and SHALL NOT make any command fail.

#### Scenario: Old workspace
- **WHEN** `review list`, `metrics`, `proposal facts` and `render` run on a ledger written before priority existed
- **THEN** each succeeds and reports those statements as unrated
