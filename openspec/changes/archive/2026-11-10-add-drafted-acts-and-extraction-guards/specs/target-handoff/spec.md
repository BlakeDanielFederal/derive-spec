# Spec Delta

## ADDED Requirements

### Requirement: Acts travel with the change
`ds2 handoff export` SHALL copy a change's `parity/acts.json` to the target byte for byte with the rest of the change and record its sha256 in the export's file baseline. In the target the file SHALL be the operator's to edit: an edit SHALL NOT change the classification `ds2 handoff check` gives any key, and a later export SHALL NOT rewrite it.

#### Scenario: The exported copy equals the run's
- **WHEN** `ds2 handoff export <run> --into <target>` exports a change whose `parity/acts.json` holds three acts
- **THEN** the target's copy has the run copy's sha256 and `handoff.json` lists `parity/acts.json` among that export's files

#### Scenario: An edited act changes no classification
- **WHEN** RULE-018's act is edited in the target's `parity/acts.json` and nothing else changes
- **THEN** `ds2 handoff check <target>` still reports RULE-018 `untouched`

### Requirement: A handed-off run's current act is the target's
For a handed-off run, the act a key's evidence is compared with SHALL be the entry in the target port change's `parity/acts.json`; for any other run it SHALL be the entry in `analysis/acts.json`.

#### Scenario: Editing the target's act makes its evidence stale
- **WHEN** RULE-018 has current `legacy` evidence and its act is then edited in the target's `parity/acts.json`
- **THEN** `ds2 acts status <target>` reports `W_EVIDENCE_STALE [RULE-018]`

### Requirement: Guidance names drafted acts
The apply guidance handoff writes into the target's config SHALL include one entry saying that a key with a drafted act in the change's `parity/acts.json` needs no action in `act.py`, that a key listed in `OVERRIDES` is acted by hand, and that a wrong drafted act is corrected in `parity/acts.json`. The entry SHALL be appended under the existing rule; entries already in a target SHALL be kept as they are.

#### Scenario: An existing target gains the entry
- **WHEN** `ds2 handoff export <run> --into <target>` runs into a target whose config already holds the earlier guidance entries
- **THEN** the config's apply guidance holds the earlier entries unchanged and the drafted-acts entry once

### Requirement: Guidance names the legacy check
The apply guidance SHALL include one entry saying: for a change with drafted acts, before implementing a key, run the harness on the change with `--legacy-only` and record it with `ds2 acts record --stdin .`; on `contradicts`, do not implement to the rule, and correct the acceptance entry and the requirement or record a `not-sure` disposition; on `broken` or `missed`, correct the act first. It SHALL be appended under the existing rule.

#### Scenario: A fresh target carries the entry
- **WHEN** `ds2 handoff export <run> --into <target>` runs into a directory with no `openspec/`
- **THEN** the target config's apply guidance holds one entry naming `--legacy-only`, `ds2 acts record --stdin .`, `contradicts` and `not-sure`
