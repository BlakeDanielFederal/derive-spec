# Spec Delta

## ADDED Requirements

### Requirement: A mid-panel resume warns that the panel runs again
When an extract invocation finds journaled per-rule P0 compliance calls recorded under the earlier per-rule keys, it SHALL warn `W_PANEL_REKEYED` once, stating that those results were not reusable and the panel runs again, and SHALL read no verdict from them.

#### Scenario: Resuming a run stopped mid-panel
- **WHEN** `ds2 resume <out>` continues a run whose journal holds `p0:<name>:j1` call records and no finished extract stage
- **THEN** the invocation records one `W_PANEL_REKEYED` warning, issues the batched compliance call, and the old records stay in the journal unread

#### Scenario: A fresh run
- **WHEN** a run's journal holds no per-rule compliance record
- **THEN** no `W_PANEL_REKEYED` warning is recorded
