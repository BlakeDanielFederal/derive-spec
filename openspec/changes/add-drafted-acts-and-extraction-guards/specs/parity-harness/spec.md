# Spec Delta

## ADDED Requirements

### Requirement: Prepare writes each change's drafted acts
When the run has an acts store, `ds2 parity prepare <run>` SHALL write `parity/acts.json` into every change it prepares, holding the stored acts of that change's rules, deterministically and with zero runner calls. A handed-off change directory SHALL be left untouched. A run with no acts store SHALL get no `parity/acts.json`, and every other file prepare writes SHALL be byte-identical to what it writes today.

#### Scenario: A change gets its rules' acts
- **WHEN** `ds2 parity prepare <run>` runs over a run whose acts store holds acts for RULE-003 and RULE-018, both in change `derive-setup`
- **THEN** `openspec/changes/derive-setup/parity/acts.json` holds exactly those two entries, each equal to its entry in `analysis/acts.json`

#### Scenario: No store, no file
- **WHEN** `ds2 parity prepare <run>` runs over a run with no `analysis/acts.json`
- **THEN** no change directory holds `parity/acts.json`

### Requirement: An acts store implies the http interface
When neither `--interface` nor the workspace config declares an interface and the run has an acts store, prepare SHALL generate for `http` and record that declaration. When the config declares `state` and the run has an acts store, prepare SHALL write no `parity/acts.json` and warn `W_ACTS_IGNORED`.

#### Scenario: Acts choose http
- **WHEN** `ds2 parity prepare <run>` runs with no flag, no `parity.interface` in the config, and an acts store
- **THEN** the harness is the `http` harness and the config gains `parity.interface: http`

#### Scenario: A declared state interface keeps its harness
- **WHEN** the config declares `parity.interface: state` and the run has an acts store
- **THEN** prepare writes the `state` harness set, writes no `parity/acts.json`, reports `W_ACTS_IGNORED`, and exits 1

### Requirement: The harness performs a drafted act
For a scenario whose key has a drafted act with steps in `<dir>/parity/acts.json`, the harness SHALL perform the act's steps in order on each system through that system's client, resolving captures separately per system, and SHALL compare the responses of the steps flagged for comparison, in step order. The action adapter SHALL NOT be called for that scenario and need not be filled in.

#### Scenario: A change runs with an untouched action adapter
- **WHEN** every scenario of a change has a drafted act and `adapters/act.py` is the shipped stub
- **THEN** the harness emits one verdict per scenario and exits 0 or 1

#### Scenario: Captures do not cross systems
- **WHEN** an act captures `token` from its first step and uses it in its second
- **THEN** the second step on the modernized system carries the token the modernized system issued

### Requirement: A verdict covers every case of a drafted act
For a drafted act with cases the harness SHALL perform the default run and every case on both systems, seeding both before each, and SHALL treat a difference in any case as a difference of the scenario: `same` only when the default run and every case match, and a `failed` reason SHALL name the first differing case. The rule's check and deliberate-difference functions SHALL receive each case's outcome beside the default one, under the case's id. `--no-cases` SHALL perform the default run only.

#### Scenario: The port differs only at the boundary
- **WHEN** both systems answer alike for RULE-031's default run and 100-character case, and the port accepts the 101-character title that legacy rejects
- **THEN** the verdict is `failed` with a reason naming the 101-character case and the differing status

#### Scenario: Cases can be skipped
- **WHEN** the harness runs with `--no-cases`
- **THEN** each drafted act is performed once per system and the verdict rests on the default run

### Requirement: A hand-written act takes precedence
A key the action adapter lists in `OVERRIDES` SHALL be performed by the adapter even when a drafted act exists for it. A key with no drafted act, or whose stored entry has no steps, SHALL be performed by the adapter as today.

#### Scenario: An override wins
- **WHEN** `adapters/act.py` declares `OVERRIDES = {"RULE-028"}` and `parity/acts.json` holds a drafted act for RULE-028
- **THEN** the harness calls the adapter for RULE-028 and performs no drafted step for it

### Requirement: The harness refuses a request that leaves the system
Before performing a drafted step the harness SHALL refuse a path that does not start with `/`, starts with `//`, or holds a scheme or host, as a setup error naming the key and the step.

#### Scenario: A hand-edited act with an absolute URL
- **WHEN** a target's `parity/acts.json` is edited so RULE-007's first step has path `http://other.test/x`
- **THEN** the harness exits 2 naming RULE-007 and that step, and sends no request

### Requirement: A broken drafted act fails its verdict
When a drafted act cannot run to its end on either system (a capture finds no value, or a reference names no capture), the harness SHALL emit `failed` for the scenario with a reason naming the system, the step, and the capture, and SHALL continue with the next scenario.

#### Scenario: Registration fails on the port
- **WHEN** the modernized system answers 500 to an act's first step, so `token` cannot be captured
- **THEN** the verdict is `failed` with a reason naming `modernized`, the step id, and `token`

### Requirement: The harness set includes the evidence adapters
The harness set SHALL include a trace adapter (start and stop of line tracing around one act on legacy) and a mutate adapter (reload legacy after a source file changed), shipped as stubs. They SHALL follow the set's existing rule: written when absent, replaced only while the whole set is untouched, never overwritten once filled in.

#### Scenario: An older untouched set gains the adapters
- **WHEN** `ds2 parity prepare <run>` runs over a workspace whose harness set is the previous release's, unedited
- **THEN** the set is replaced by the current templates and `adapters/trace.py` and `adapters/mutate.py` exist

#### Scenario: A filled-in set keeps its files
- **WHEN** the workspace's `adapters/act.py` was edited and the harness is the previous release's
- **THEN** the existing files are kept, the two absent adapters are written, and `W_PARITY_HARNESS_KEPT` is reported

### Requirement: Prepare over a target writes a missing acts file
`ds2 parity prepare <target>` SHALL write an active port change's `parity/acts.json` when the file is absent and the run's acts store holds acts for the change's keys, and SHALL never rewrite one that exists.

#### Scenario: A target handed off before acts existed
- **WHEN** the run was handed off, `ds2 acts draft <run>` ran afterwards, and `ds2 parity prepare <target>` runs
- **THEN** each active port change with drafted keys gains `parity/acts.json`

#### Scenario: An edited acts file is kept
- **WHEN** a port change's `parity/acts.json` was edited in the target and `ds2 parity prepare <target>` runs
- **THEN** the file keeps its sha256

### Requirement: Parity status reports guard evidence
When the run has an acts store or an evidence store, `ds2 parity status` SHALL add per change an `evidence` block counting its rules by act kind and by current `legacy`, `coverage` and `mutation` result, and SHALL report the `W_LEGACY_CONTRADICTS`, `W_ACT_BROKEN`, `W_ACT_UNREACHED`, `W_ACT_SURVIVED` and `W_EVIDENCE_STALE` warnings of that change's rules. `closed` and `missing` SHALL be computed as before. A run with neither store SHALL get no `evidence` block.

#### Scenario: A same verdict from an act that missed its lines
- **WHEN** RULE-028 has a current `same` verdict and a current `missed` coverage entry, and every ledger row is proven
- **THEN** `ds2 parity status <run> --json` reports the change `closed: true`, its `evidence.coverage.missed` as 1, and `W_ACT_UNREACHED [RULE-028]`

#### Scenario: A run without acts reports as before
- **WHEN** `ds2 parity status <run> --json` runs over a run with no acts store and no evidence store
- **THEN** no change entry has an `evidence` key

### Requirement: Status holds a change that legacy contradicts
`ds2 parity status` SHALL NOT name as `next` a change one of whose keys has current `legacy` evidence `contradicts`; it SHALL name the following implementable change instead, or none, and SHALL list each skipped change with its contradicted keys under `held`. Current `broken`, `missed` and `survived` evidence SHALL NOT hold a change. A status with no held change SHALL carry no `held` key.

#### Scenario: The first change is contradicted
- **WHEN** `derive-setup` and `derive-alpha` are both implementable in that order, and RULE-001 of `derive-setup` has current `legacy` evidence `contradicts`
- **THEN** `ds2 parity status <run> --json` reports `next: derive-alpha` and `held: [{"change": "derive-setup", "keys": ["RULE-001"]}]`

#### Scenario: An act problem does not hold a change
- **WHEN** RULE-001 of `derive-setup` has current `coverage` evidence `missed` and no `contradicts`
- **THEN** `next` is `derive-setup` and the payload has no `held` key

#### Scenario: Stale evidence does not hold a change
- **WHEN** RULE-001's `contradicts` record witnessed a scenario that has since been corrected
- **THEN** `next` is `derive-setup` and the payload has no `held` key
