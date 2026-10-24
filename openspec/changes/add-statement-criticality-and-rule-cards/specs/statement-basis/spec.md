# Spec Delta

## MODIFIED Requirements

### Requirement: Basis reaches review and hand-off artifacts
The basis and its reasons SHALL appear in the traceability sidecar for each requirement, in the `review list` entry, in `proposal facts` per statement, and as counts in `derive-spec metrics`.

#### Scenario: Sidecar
- **WHEN** `derive-spec render` writes the sidecar for a package
- **THEN** each requirement entry includes its basis and reasons

#### Scenario: Review queue order
- **WHEN** two statements have the same judge verdict, quality label and criticality
- **THEN** the `inferred` one ranks ahead of the `direct` one in `review list`

#### Scenario: Unmeasured and direct keep their order
- **WHEN** an `unmeasured` statement and a `direct` statement have the same judge verdict, quality label and criticality
- **THEN** `review list` orders them by id, so re-drafting a statement does not move it behind older unmeasured ones

#### Scenario: Metrics
- **WHEN** `derive-spec metrics` runs
- **THEN** it reports the number of statements per basis value
