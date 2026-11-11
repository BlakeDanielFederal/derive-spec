# Spec Delta

## ADDED Requirements

### Requirement: The legacy-only check needs no state reader unless an act reads state
Under `--legacy-only`, when no drafted act of the run has an expectation on `state.*` (in the act or a case), the harness SHALL read an absent or unfilled read adapter as an empty state and run. When one does, an unfilled read adapter SHALL stay a setup error naming the first such key. Parity mode SHALL still require the read adapter.

#### Scenario: Responses only, no reader
- **WHEN** `harness.py analysis/legacy-check --legacy-only` runs with the shipped `read_db.py`, and no act's expectations read `state.*`
- **THEN** it prints one `legacy` entry per scenario and exits 0 or 1

#### Scenario: An act reads state
- **WHEN** one act expects `state.users` and `read_db.py` is the shipped stub
- **THEN** the harness exits 2 naming that act's key and the read adapter, and prints no evidence

#### Scenario: Parity still needs the reader
- **WHEN** the harness runs in parity mode with the shipped `read_db.py`
- **THEN** it exits 2 naming the read adapter
