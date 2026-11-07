# parity-harness Specification

## Purpose
Witnesses that the rebuilt system behaves like the legacy one: identical seeded data on
both stacks, the same action on each, and outcomes that reduce each database snapshot to
what one rule's own WHEN/THEN expects — generated deterministically from the gate-passed
change packages, run by the project's runtime through adapters, and recorded where status
and the tracker can see it.

## Requirements

### Requirement: Prepare generates per-package parity skeletons
`ds2 parity prepare` SHALL write, into every gate-passed change directory that has not been handed off:
`parity/scenarios.json` with one entry per rule of the change (key = ruleId, act
skeleton from the rule's WHEN, `expected` from its THEN, the card's Given and edge
cases as context), plus a `parity/seed.sql` and a `tests/acceptance.md`. A handed-off
change directory SHALL be left untouched and listed as kept. Everything
SHALL be deterministic — zero runner calls.

#### Scenario: A change's scenarios mirror its rules
- **WHEN** `parity prepare` runs over a run whose gate-passed change holds three rules
- **THEN** its `parity/scenarios.json` holds three entries keyed by rule id, each with an act skeleton from its WHEN and an `expected` from its THEN

#### Scenario: A handed-off change is not rewritten
- **WHEN** `parity prepare` runs over a run whose `.derive-spec/handoff.json` lists one of its two gate-passed changes
- **THEN** the listed change's `parity/` and `tests/acceptance.md` keep their sha256, the change is listed as kept, and the other change's files are written

### Requirement: Seeds come from consumed data objects
`parity/seed.sql` SHALL be generated from the data objects the change's rules consume —
each object named with its source citation and fields, and one declared reserved-id
range. Because generation reads the same state the specs came from, a seed SHALL never
name an object the change's rules do not consume.

#### Scenario: Seeds name only consumed objects
- **WHEN** a change's rules consume exactly the `Employee` and `Branch` data objects
- **THEN** its `parity/seed.sql` names only `Employee` and `Branch`, each with fields and a source citation, and declares one reserved-id range

### Requirement: One harness, workspace-central, write-once
`parity prepare` SHALL ship one generic harness into the workspace
(`.derive-spec/parity/harness.py`: iterate scenarios → act via adapters → snapshot →
reduce to the seeded objects → compare → emit verdicts JSON) and the adapter seams a
project fills in (form-login client, JWT client, DB reader, align). Harness and adapters
SHALL be written only when absent — a re-run SHALL never clobber a filled-in adapter.

#### Scenario: Filled-in adapters survive a re-prepare
- **WHEN** `parity prepare` runs twice and an adapter file was edited between runs
- **THEN** the edited adapter is kept and the command reports it kept

### Requirement: Verdicts are recorded, not executed, by the CLI
`ds2 parity record --stdin` SHALL validate verdict keys against the change's scenarios
and the vocabulary `same` / `meets` / `expected_diff` / `failed`, and SHALL append
verdicts (with run id and date) to the run's parity store. Invalid keys or verdicts
SHALL be `E_PARITY_*` findings. The CLI SHALL NOT execute the harness, log into
systems, or drive databases.

#### Scenario: A same verdict lands on its rule
- **WHEN** `parity record` ingests a `same` verdict for RULE-007's scenario
- **THEN** the store gains a parity record naming the rule, verdict, run id, and date

#### Scenario: An expected difference needs its disposition
- **WHEN** `parity record` ingests `expected_diff` for a rule with no recorded `change` disposition
- **THEN** an `E_PARITY_*` finding names the rule and nothing is recorded

#### Scenario: A backed expected difference records with its source
- **WHEN** `parity record` ingests `expected_diff` for a rule whose recorded `change` disposition note says "round half-up instead"
- **THEN** the store records the verdict and carries the disposition note verbatim

### Requirement: Outcomes are database state
The harness template's comparison SHALL reduce outcomes to database state of the objects
the package's seed names. HTTP status codes and message text SHALL NOT count as outcomes.

#### Scenario: Same data, different message text
- **WHEN** both stacks produce the same row changes but different response messages
- **THEN** the comparison emits `same`

### Requirement: Parity status warns what is missing
`ds2 parity status` SHALL report, per gate-passed change, rules with and without
verdicts, SHALL warn `W_PARITY_MISSING` for rules without (exiting 1 when any), and
SHALL name the first implementable change. The workspace `openspec/config.yaml` SHALL
gain the parity keys (harness path, run command, env-referenced connection profiles,
per-package selection rule) only when absent — an edited config is never overwritten.

#### Scenario: A fresh prepare reports everything missing
- **WHEN** `parity status` runs after `parity prepare` with no verdicts recorded
- **THEN** it warns `W_PARITY_MISSING` naming each change's uncovered rules and exits 1

#### Scenario: An edited config keeps its edits
- **WHEN** `parity prepare` runs over a workspace whose `config.yaml` was hand-edited
- **THEN** the file keeps its edits and gains only the missing parity keys

### Requirement: Parity commands resolve a handed-off target
`ds2 parity status` and `ds2 parity record` given a directory that holds `.derive-spec/run.json` and no run state SHALL act on the run that pointer names. A pointer naming a directory without run state SHALL be an `E_CONFIG` finding, exiting 2.

#### Scenario: Status from the target reports the run
- **WHEN** `ds2 parity status <target> --json` runs in a handed-off target
- **THEN** it prints the same payload as `ds2 parity status <run> --json`

#### Scenario: Record from the target lands in the run
- **WHEN** harness verdicts are piped to `ds2 parity record --stdin <target>`
- **THEN** they are validated and appended to `<run>/.derive-spec/parity.json`, and nothing is written in the target

#### Scenario: A dangling pointer is reported
- **WHEN** the target's `.derive-spec/run.json` names a directory that no longer holds `.derive-spec/state.json`
- **THEN** `ds2 parity status <target>` exits 2 with `E_CONFIG` naming the missing run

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
