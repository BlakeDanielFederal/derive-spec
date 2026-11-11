# Spec Delta

## MODIFIED Requirements

### Requirement: A malformed config is a setup error
A config file that is missing, unreadable, not valid YAML, not of the config's shape, or holding a key the config does not define SHALL exit 2 with `E_CONFIG` naming the file (and the key, for an unknown one), from every command that reads one, including `ds2 doctor`.

#### Scenario: Unclosed YAML
- **WHEN** `ds2 run <src> --config bad.yaml` runs and `bad.yaml` holds `runner: [unclosed`
- **THEN** it exits 2 with `E_CONFIG` naming `bad.yaml`, without a traceback

#### Scenario: Doctor with a missing config
- **WHEN** `ds2 doctor --config /nonexistent.yaml` runs
- **THEN** it exits 2 with `E_CONFIG`

#### Scenario: A misspelled key
- **WHEN** `ds2 status --config derive-spec.yaml` runs and the file holds `runer: {type: claude}`
- **THEN** it exits 2 with `E_CONFIG` naming `derive-spec.yaml` and `runer`
