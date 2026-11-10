# Spec Delta

## ADDED Requirements

### Requirement: Apply checks legacy before implementing
The schema's apply instruction SHALL direct, for a change that has `parity/acts.json`, before any test or implementation of a key: run `python .derive-spec/parity/harness.py openspec/changes/<change-id> --legacy-only`, pipe its output to `ds2 acts record --stdin .`, and read `ds2 acts status .`. It SHALL state that a key with a drafted act needs no action in `act.py`.

#### Scenario: The instruction names the check before the tests
- **WHEN** `openspec instructions apply --change <exported-change> --json` runs in a handed-off target
- **THEN** its instruction names `--legacy-only`, `ds2 acts record --stdin .` and `ds2 acts status .` before the step that writes the tests red

### Requirement: Apply reacts to each legacy result
The apply instruction SHALL direct, per key: on `contradicts`, stop, do not implement to the rule, and either correct the acceptance entry and the requirement to what legacy does or record `ds2 packet set . <key> not-sure` with a note; on `broken` or `missed`, correct the act in `parity/acts.json` or act by hand through `OVERRIDES`, then run the check again; on `holds` or `unchecked`, continue.

#### Scenario: The instruction names the three reactions
- **WHEN** the bundled schema's apply instruction is read
- **THEN** it names `contradicts` with correcting the acceptance entry and the requirement or `not-sure`, names `broken` and `missed` with correcting the act, and names `holds` and `unchecked` with continuing
