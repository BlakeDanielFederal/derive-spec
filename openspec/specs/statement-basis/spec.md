# statement-basis Specification

## Purpose
Every accepted statement records whether it rests directly on shown code or on inferred call edges, so reviewers and the proposal stage can see how much weight it carries.

## Requirements

### Requirement: Basis is computed, not declared
When `derive-spec submit` accepts a statement, it SHALL compute the statement's basis from its evidence and the bundle, and SHALL ignore any basis the drafter supplies.

#### Scenario: Drafter supplies a basis
- **WHEN** a submission statement includes a `basis` field
- **THEN** submit rejects it with `E_SCHEMA` because the field is not part of the draft schema

#### Scenario: Computed value
- **WHEN** a statement is accepted
- **THEN** its ledger entry carries a basis of `direct`, `inferred` or `unmeasured`

### Requirement: Direct basis
A statement SHALL have basis `direct` when every method it cites has path confidence 1.0 in a bundle that measured unknowns.

#### Scenario: Evidence on a wired path
- **WHEN** all cited methods are reached through edges of confidence 1.0
- **THEN** the statement's basis is `direct`

### Requirement: Inferred basis with reasons
A statement SHALL have basis `inferred` when any cited method has path confidence below 1.0, and the ledger entry SHALL list each edge below 1.0 on the cited method's best path as caller, callee, call-site line and candidate count.

#### Scenario: Cited implementation of an ambiguous call
- **WHEN** a statement cites one of three candidate implementations reached through a 0.333 edge
- **THEN** its basis is `inferred` with that edge listed as a reason

### Requirement: Basis is cleared on revision
Revising a statement with `revise:<id>` SHALL recompute its basis from the new evidence and the new bundle, and SHALL NOT keep the previous value.

#### Scenario: Revision moves to a wired method
- **WHEN** a revision cites a method on a confidence 1.0 path
- **THEN** the basis changes from `inferred` to `direct`

### Requirement: Basis reaches review and hand-off artifacts
The basis and its reasons SHALL appear in the traceability sidecar for each requirement, in the `review list` entry, in `proposal facts` per statement, and as counts in `derive-spec metrics`.

#### Scenario: Sidecar
- **WHEN** `derive-spec render` writes the sidecar for a package
- **THEN** each requirement entry includes its basis and reasons

#### Scenario: Review queue order
- **WHEN** two statements have the same judge verdict, quality label and priority
- **THEN** the `inferred` one ranks ahead of the `direct` one in `review list`

#### Scenario: Unmeasured and direct keep their order
- **WHEN** an `unmeasured` statement and a `direct` statement have the same judge verdict, quality label and priority
- **THEN** `review list` orders them by id, so re-drafting a statement does not move it behind older unmeasured ones

#### Scenario: Metrics
- **WHEN** `derive-spec metrics` runs
- **THEN** it reports the number of statements per basis value

### Requirement: Existing ledgers keep working
A ledger entry with no basis SHALL be read as `unmeasured` by every command that reports basis, and SHALL NOT make any command fail.

#### Scenario: Old workspace
- **WHEN** `review list`, `proposal facts` or `metrics` run on a ledger written before this change
- **THEN** they succeed and show `unmeasured` for those entries
