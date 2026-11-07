# Spec Delta

## ADDED Requirements

### Requirement: A handed-off run's parity set is its reconciled keys
For a run with a handoff record, `ds2 parity record` and `ds2 parity status` SHALL use, per `legacy-port` change in the target, its reconciled keys — refuted keys and `skip`-backed omitted keys removed, added keys included — with each scenario read from the change's target acceptance entry.

#### Scenario: A refuted rule takes no verdict
- **WHEN** `ds2 parity record --stdin <target>` ingests a verdict for a key classified `refuted`
- **THEN** an `E_PARITY_UNKNOWN` finding names the key and nothing is recorded

#### Scenario: An added rule takes a verdict
- **WHEN** `ds2 parity record --stdin <target>` ingests a `same` verdict for `derive-article-favorites/h1`
- **THEN** the run's parity store gains a record for that key and change

#### Scenario: A hand-written port change is reported
- **WHEN** the target holds a hand-written `legacy-port` change with two acceptance entries and no verdicts
- **THEN** `ds2 parity status <target>` reports that change with both keys missing

### Requirement: Verdicts carry their scenario's hash
`ds2 parity record` SHALL store, with each verdict, the sha256 of the normalized scenario — its Given, When, Then, edge cases, and citation — that the verdict witnessed: the `scenarioHash` the verdict carries when present, otherwise the hash of the key's current scenario. When a carried hash differs from the current scenario's hash, `ds2 parity record` SHALL still store the verdict and SHALL warn `W_PARITY_STALE` naming the key.

#### Scenario: A recorded verdict names its scenario
- **WHEN** a `same` verdict for RULE-001 carrying no `scenarioHash` is recorded
- **THEN** its record in `.derive-spec/parity.json` carries a `scenarioHash` equal to the hash of RULE-001's current scenario

#### Scenario: A verdict keeps the hash it witnessed
- **WHEN** the harness emits a verdict for RULE-001, the operator then corrects RULE-001's `Then:` line, and the harness output is recorded with `ds2 parity record --stdin <target>`
- **THEN** the record carries the hash the harness echoed, not the corrected scenario's, and the command warns `W_PARITY_STALE` naming RULE-001

### Requirement: Scenario files and the harness carry scenario hashes
`ds2 parity prepare`, over a run or a target, SHALL write each scenario's hash as `hash` in `parity/scenarios.json`, computed by the same normalization for scenarios built from the catalog and from acceptance entries; the generated harness SHALL copy each scenario's `hash` onto its verdict as `scenarioHash`, beside the scenario file's `change`.

#### Scenario: An untouched rule hashes the same on both sides
- **WHEN** `ds2 parity prepare <run>` writes RULE-001's scenario and, after handoff, `ds2 parity prepare <target>` rewrites it from the untouched acceptance entry
- **THEN** both `parity/scenarios.json` files carry the same `hash` for RULE-001

#### Scenario: Harness output records unchanged
- **WHEN** the generated harness, with its seams filled, runs over a prepared change and its output is piped to `ds2 parity record --stdin`
- **THEN** every verdict carries the change id and its scenario's `hash` as `scenarioHash`, and all are recorded with no finding

### Requirement: Edited scenarios make verdicts stale
`ds2 parity status` SHALL treat a key whose latest verdict's hash differs from its current scenario's hash as having no current verdict and SHALL warn `W_PARITY_STALE` naming it, exiting 1. A verdict recorded without a hash SHALL count as current only when its key is classified `untouched` or the run has no handoff record.

#### Scenario: Re-fixing a passed rule re-opens it
- **WHEN** RULE-001 has a `same` verdict and the operator then corrects its `Then:` line in the target
- **THEN** `ds2 parity status <target>` warns `W_PARITY_STALE` naming RULE-001 and exits 1

#### Scenario: An old verdict on an untouched rule stands
- **WHEN** RULE-004 carries a verdict recorded before hashes existed and is classified `untouched`
- **THEN** `ds2 parity status <target>` counts RULE-004 as covered

### Requirement: Prepare over a target regenerates scenario files
`ds2 parity prepare <target>` SHALL rewrite only `parity/scenarios.json` of each active `legacy-port` change in the target, from its acceptance entries, recording `tests/acceptance.md` as the source and each scenario's hash; it SHALL leave acceptance files, seeds, specs, and archived changes untouched.

#### Scenario: A correction reaches the harness input
- **WHEN** the operator corrects RULE-001's `Then:` line and runs `ds2 parity prepare <target>`
- **THEN** the change's `parity/scenarios.json` carries the corrected expectation and the new hash, and its `parity/seed.sql` and `tests/acceptance.md` keep their sha256
