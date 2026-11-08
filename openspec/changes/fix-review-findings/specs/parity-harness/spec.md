# Spec Delta

## ADDED Requirements

### Requirement: Responses compare with their JSON types
Under the `http` interface, two normalized responses SHALL match only when they are equal and of the same JSON type at every position, so that `true`, `1`, and `1.0` are three different values. Database state SHALL compare as the read-state adapter returns it.

#### Scenario: A boolean that became a number
- **WHEN** under `http` the legacy response is `{"following": 1}` and the modernized one is `{"following": true}`, with equal state
- **THEN** the harness emits `failed` for the scenario, naming `responses[0].body.following`

#### Scenario: An integer that became a float
- **WHEN** under `http` the legacy response carries `"count": 3` and the modernized one `"count": 3.0`
- **THEN** the harness emits `failed`

### Requirement: Redirects are compared, not followed
Under the `http` interface, the harness client SHALL NOT follow redirects. A 3xx answer SHALL be the action's response, and its status and redirect target SHALL be compared as outcomes.

#### Scenario: Different redirects to equal pages
- **WHEN** the legacy system answers `POST /login` with `302` to `/home` and the modernized one with `303` to `/dashboard`
- **THEN** the harness emits `failed`, naming the first difference in the responses

#### Scenario: A redirect to another host
- **WHEN** an action's answer redirects to a host the harness cannot reach
- **THEN** the redirect is recorded as the response, and no setup error is raised for it

### Requirement: An unreadable verdict store is never overwritten
When `.derive-spec/parity.json` exists but cannot be read as a parity store, `ds2 parity record` SHALL refuse with `E_CONFIG` naming the file, exit 2, and write nothing. `ds2 parity status` SHALL report the same finding instead of treating the store as empty.

#### Scenario: One hand-edited verdict
- **WHEN** the store holds two verdicts, one hand-edited to `"verdict": "Same"`, and `ds2 parity record --stdin <run>` ingests a third
- **THEN** it exits 2 with `E_CONFIG` naming `parity.json`, and the file keeps its sha256

### Requirement: Handed-off status reports key errors
For a run with a handoff record, `ds2 parity status` SHALL report each `E_HANDOFF_KEY` the reconciliation finds, SHALL count a key that a requirement carries without an acceptance entry as a rule without a verdict, and SHALL exit 1 while any is reported.

#### Scenario: An entry deleted while its requirement stays
- **WHEN** the operator deletes RULE-001's acceptance entry from `derive-setup` in the target and keeps its requirement
- **THEN** `ds2 parity status <target>` reports `E_HANDOFF_KEY` naming `derive-setup` and RULE-001, lists RULE-001 as missing, and exits 1

### Requirement: A port change without a seed gets a placeholder
`ds2 parity prepare <target>` SHALL write `parity/seed.sql` into each active `legacy-port` change that has none, as a placeholder of comment lines naming the change, so the harness can run its scenarios. It SHALL never replace an existing seed.

#### Scenario: A hand-written port change becomes runnable
- **WHEN** a target holds a hand-written `legacy-port` change with acceptance entries and no `parity/seed.sql`, and `ds2 parity prepare <target>` runs
- **THEN** the change gains `parity/scenarios.json` and a comment-only `parity/seed.sql`, and the harness run on it reads both without a setup error

## MODIFIED Requirements

### Requirement: Prepare over a target regenerates scenario files
`ds2 parity prepare <target>` SHALL rewrite only `parity/scenarios.json` of each active `legacy-port` change in the target, from its acceptance entries, recording `tests/acceptance.md` as the source and each scenario's hash. It SHALL apply the harness upgrade rule to the target's `.derive-spec/parity/`, SHALL write the target's `openspec/config.yaml` only when `--interface` is given, and SHALL leave acceptance files, existing seeds, specs, and archived changes untouched.

#### Scenario: A correction reaches the harness input
- **WHEN** the operator corrects RULE-001's `Then:` line and runs `ds2 parity prepare <target>`
- **THEN** the change's `parity/scenarios.json` carries the corrected expectation and the new hash, and its `parity/seed.sql` and `tests/acceptance.md` keep their sha256

#### Scenario: A target's config keeps its own text
- **WHEN** `ds2 parity prepare <target>` runs without `--interface` over a target whose config has no `parity` block
- **THEN** the target's `openspec/config.yaml` keeps its sha256

#### Scenario: A target's stub harness is upgraded
- **WHEN** a target holds the harness and adapters exactly as handoff exported them, and `ds2 parity prepare <target> --interface http` runs
- **THEN** the target's harness becomes the HTTP harness, the target's `openspec/config.yaml` records `parity.interface: http`, and the run's files keep their sha256

