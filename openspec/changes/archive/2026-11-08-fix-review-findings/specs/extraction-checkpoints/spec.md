# Spec Delta

## MODIFIED Requirements

### Requirement: Id-keyed consumers refuse a partial catalog
`ds2 group`, `ds2 propose`, `ds2 packet build`, `ds2 packet ingest`, and `ds2 parity prepare` SHALL refuse a partial catalog with `E_EXTRACT_PARTIAL` (exit 2, naming the current phase) and write nothing; `ds2 status` and `ds2 report` SHALL render a partial catalog as partial with its progress counts.

#### Scenario: Grouping a checkpoint is refused
- **WHEN** `ds2 group <out>` runs while `rules_result.json` is `partial: true`
- **THEN** the command exits 2 with `E_EXTRACT_PARTIAL` naming the phase and no `GROUPINGS.json` is written

#### Scenario: Status shows live counts
- **WHEN** `ds2 status <out>` runs mid-extraction
- **THEN** the output names the phase and the candidate, confirmed, and rejected counts from the checkpoint

#### Scenario: Redrafting over a checkpoint is refused
- **WHEN** `ds2 propose <out> --only payroll-guards --redraft` runs while `rules_result.json` is `partial: true` beside an earlier `GROUPINGS.json`
- **THEN** the command exits 2 with `E_EXTRACT_PARTIAL`, makes no runner call, and the change directory keeps its files

#### Scenario: Ingesting over a checkpoint is refused
- **WHEN** `ds2 packet ingest --stdin <out>` runs while `rules_result.json` is `partial: true`
- **THEN** the command exits 2 with `E_EXTRACT_PARTIAL`, not `E_PACKET_UNKNOWN`, and the dispositions store is unchanged
