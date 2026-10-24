# Spec Delta

## Purpose

Mark how much each statement matters (P0 critical, P1 normal, P2 display or convenience), so that review, the proposal's Behavior Contract and later verification spend their effort on the requirements that must not break.

## ADDED Requirements

### Requirement: Drafts may declare criticality
A draft SHALL accept an optional `criticality` of `P0`, `P1` or `P2`. A `P0` draft SHALL also carry a non-empty `criticality_reason`. Submit SHALL store both on the statement's ledger entry, and SHALL NOT write either into the SpecStatements document.

#### Scenario: Critical draft accepted
- **WHEN** a draft sets `criticality` to `P0` with a `criticality_reason`, and passes every other check
- **THEN** submit accepts it and the ledger entry records criticality `P0` with that reason as drafted

#### Scenario: Critical draft without a reason
- **WHEN** a draft sets `criticality` to `P0` with no `criticality_reason`
- **THEN** submit rejects it with `E_SCHEMA` naming the missing reason

#### Scenario: Unknown value
- **WHEN** a draft sets `criticality` to `P3`
- **THEN** submit rejects it with `E_SCHEMA`

#### Scenario: Statement document unchanged
- **WHEN** a draft with `criticality` is accepted
- **THEN** the package's statements file holds no `criticality` or `criticality_reason` field and still validates against the SpecStatements schema

### Requirement: Missing criticality is warned
Submit SHALL accept a draft that sets no criticality and SHALL return the warning `W_CRITICALITY_MISSING` for it, on `--dry-run` as well as on a real submit.

#### Scenario: Draft from an older skill
- **WHEN** a draft without `criticality` passes every other check
- **THEN** submit accepts it with `W_CRITICALITY_MISSING` among its warnings, and its criticality reads as unrated

### Requirement: A person can set criticality
`derive-spec review set <ID> --criticality P0|P1|P2` SHALL record the person's criticality with the review mark, using the `--note` text as its reason. That value SHALL take precedence over the drafted one wherever criticality is reported. An unknown value SHALL be a usage error (exit 2) that changes nothing.

#### Scenario: Override
- **WHEN** a statement drafted as `P1` gets `review set CASE-013 --status accepted --by ana --criticality P0 --note "moves a case's status"`
- **THEN** every report of its criticality shows `P0`, set by review, with that note as its reason

#### Scenario: Bad value
- **WHEN** `review set` is given `--criticality high`
- **THEN** it exits 2 naming the allowed values and the ledger is unchanged

### Requirement: A revision re-reads criticality
A revision SHALL replace the drafted criticality with the revising draft's value, or with none when the draft sets none. A person's criticality SHALL be cleared together with the rest of the review mark, as a revision clears it today, and the revision's history entry SHALL name it.

#### Scenario: Revised without criticality
- **WHEN** a `P0` statement is revised by a draft that sets no criticality
- **THEN** the statement reads as unrated, the warning `W_CRITICALITY_MISSING` is returned, and the earlier value is kept in the entry's versions

### Requirement: Review queue orders by criticality within a rank
Within each review rank, `review list` SHALL order statements `P0` first, then `P1`, `P2`, and unrated last. The existing basis tiebreak and then the id SHALL decide ties between equal criticality. Each item SHALL carry its `criticality`, while the existing `priority` field keeps its high/normal meaning.

#### Scenario: Critical first
- **WHEN** a `P2` statement and a `P0` statement have the same judge verdict and quality label
- **THEN** the `P0` statement is listed first

#### Scenario: JSON item
- **WHEN** `review list --json` runs
- **THEN** each item has a `criticality` of `P0`, `P1`, `P2` or `unrated`, and `priority` is still `high` or `normal`

### Requirement: Criticality reaches facts, sidecar and metrics
Each statement's criticality and its source (drafted or review) SHALL appear in `proposal facts` and in the traceability sidecar. `derive-spec metrics` SHALL count live statements per criticality value, unrated included.

#### Scenario: Metrics
- **WHEN** `derive-spec metrics --json` runs on a package with two `P0` statements and one unrated statement
- **THEN** its `by_criticality` reports `P0: 2` and `unrated: 1`

### Requirement: Existing ledgers keep working
A ledger entry with no criticality SHALL read as unrated in every command that reports criticality, and SHALL NOT make any command fail.

#### Scenario: Old workspace
- **WHEN** `review list`, `metrics`, `proposal facts` and `render` run on a ledger written before criticality existed
- **THEN** each succeeds and reports those statements as unrated
