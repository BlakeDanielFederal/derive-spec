# Spec Delta

## ADDED Requirements

### Requirement: Prepare writes the ledger beside the acceptance file
`ds2 parity prepare` over a run SHALL write `tests/test-plan.md` into every gate-passed change it prepares, generated from the change's spec scenarios (see `test-plan-ledger`), and SHALL leave a handed-off change's ledger untouched like its other files. Zero runner calls.

#### Scenario: The ledger is written beside the acceptance file
- **WHEN** `parity prepare` runs over a run whose gate-passed change's spec holds five keyed scenarios
- **THEN** the change's `tests/test-plan.md` holds five generated rows and is listed among the written files

#### Scenario: A handed-off change's ledger is kept
- **WHEN** `parity prepare` runs over a run whose `.derive-spec/handoff.json` lists a change with a filled `tests/test-plan.md`
- **THEN** that ledger keeps its sha256 and the change is listed as kept

### Requirement: Prepare over a target merges the ledger
`ds2 parity prepare <target>` SHALL merge each active `legacy-port` change's `tests/test-plan.md` from its specs (see `test-plan-ledger`), creating one for a change that has none, while acceptance files, existing seeds, specs, and archived changes stay untouched.

#### Scenario: A hand-written port change gets its ledger
- **WHEN** a port change written by hand in the target has a keyed spec and no `tests/test-plan.md`, and `ds2 parity prepare <target>` runs
- **THEN** the change gains a `tests/test-plan.md` with one generated row per scenario

#### Scenario: An archived change is left alone
- **WHEN** `ds2 parity prepare <target>` runs over a target whose archive holds a port change without a ledger
- **THEN** the archived change gains no file

### Requirement: Status reports closure over both kinds of evidence
`ds2 parity status` SHALL report the ledger's rows per change and `closed` as `test-plan-ledger` defines them, beside the verdict coverage it already reports; `W_PARITY_MISSING`, the `missing` total and `next` SHALL be unchanged by the ledger.

#### Scenario: A fresh prepare reports both open
- **WHEN** `parity status` runs after `parity prepare` with no verdicts recorded and no row filled
- **THEN** it warns `W_PARITY_MISSING` naming each change's uncovered rules, `W_TESTPLAN_OPEN` naming its generated rows, reports `closed: false`, and exits 1

### Requirement: Scenarios carry their anchor and other sightings outside the hash
`parity/scenarios.json` entries SHALL carry `anchor` (the rule's recorded anchor, or `""`) and `alsoCited` (the rule's further ranges, or `[]`), from the catalog over a run and from the acceptance entry's `Anchor:` and `Also cited:` lines over a target. The scenario `hash` SHALL stay computed over Given, When, Then, edge cases and citation only.

#### Scenario: Adding an anchor keeps verdicts current
- **WHEN** a rule with a recorded `same` verdict gains an `Anchor:` line in its acceptance entry and `ds2 parity prepare <target>` runs
- **THEN** its scenario carries the anchor, its `hash` is unchanged, and `ds2 parity status` still counts the verdict as current

#### Scenario: A pre-anchor entry still prepares
- **WHEN** an acceptance entry has no `Anchor:` or `Also cited:` line
- **THEN** its scenario carries `anchor: ""` and `alsoCited: []` and no finding is reported

### Requirement: A failed verdict names its citation
The generated harness SHALL print, for every `failed` verdict, the scenario's citation and anchor on its stderr summary line, and SHALL include them in the verdict's `reason`. The shipped harness texts SHALL be registered as new digests so an untouched set is upgraded and an edited one kept.

#### Scenario: The failure line points at the legacy code
- **WHEN** a scenario cited `conduit/user/views.py:40-52` with anchor `update_user` fails on a state difference
- **THEN** the harness's stderr line for that key names `conduit/user/views.py:40-52` and `update_user`, and the recorded verdict's `reason` carries them after the difference

#### Scenario: The new harness replaces an untouched set
- **WHEN** a workspace holds the previous shipped harness and stub adapters unedited and `ds2 parity prepare` runs
- **THEN** the harness is replaced by the new text, the previous digests remain registered, and no `W_PARITY_HARNESS_KEPT` is reported
