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
(`.derive-spec/parity/harness.py`: per scenario, seed both systems → act on each → read
each system's state → normalize → compare → emit verdicts JSON) and the adapter seams a
project fills in (act, seed, read state, per-rule checks, deliberate differences, extra
volatile keys). An absent harness or adapter SHALL be written. A filled-in adapter SHALL
never be overwritten.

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

### Requirement: Parity status warns what is missing
`ds2 parity status` SHALL report, per gate-passed change, rules with and without
verdicts, SHALL warn `W_PARITY_MISSING` for rules without (exiting 1 when any), and
SHALL name the first implementable change. A run's `openspec/config.yaml` SHALL gain
each missing parity key (harness, run command, profiles, selection rule, a declared
interface and its URL variables) as text, keeping existing keys and comments. A
target's config SHALL gain only a declared interface and its variable names.

#### Scenario: A fresh prepare reports everything missing
- **WHEN** `parity status` runs after `parity prepare` with no verdicts recorded
- **THEN** it warns `W_PARITY_MISSING` naming each change's uncovered rules and exits 1

#### Scenario: An edited config keeps its edits
- **WHEN** `parity prepare` runs over a workspace whose `config.yaml` was hand-edited
- **THEN** the file keeps its edits and gains only the missing parity keys

#### Scenario: A comment survives
- **WHEN** `parity prepare --interface http` runs over a config whose `parity` block carries a comment line and no `interface` key
- **THEN** the comment line is unchanged and the block gains `interface: http`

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

### Requirement: The parity interface is declared once
`ds2 parity prepare <run|target> --interface http|state` SHALL record the interface as `parity.interface` in that workspace's `openspec/config.yaml`, with the two base-URL variable names for `http`, and SHALL generate the harness for it. A later prepare without the flag SHALL use the recorded interface. A run that declares none SHALL be `state`; a target that declares none SHALL use its run's declaration. Without the flag, no `interface` key SHALL be written.

#### Scenario: Declaring HTTP
- **WHEN** `ds2 parity prepare <run> --interface http` runs over a run whose config has no `parity` block
- **THEN** `openspec/config.yaml` gains `parity.interface: http` and the two base-URL variable names, and `.derive-spec/parity/harness.py` is the HTTP harness

#### Scenario: The declaration persists
- **WHEN** `ds2 parity prepare <run>` runs again without `--interface`
- **THEN** it generates the HTTP harness from the recorded interface

#### Scenario: No declaration stays database-only
- **WHEN** `ds2 parity prepare <run>` runs over a run whose config names no interface
- **THEN** the harness is the database-only harness and the config gains no `interface` key

#### Scenario: A target follows its run's declaration
- **WHEN** the run declares `http`, its target's config names no interface, and `ds2 parity prepare <target>` runs without `--interface`
- **THEN** the target's harness is the HTTP harness and the target's `openspec/config.yaml` keeps its sha256

### Requirement: A contradicting interface flag is refused
When `--interface` names a different interface than the workspace config records, `ds2 parity prepare` SHALL exit 2 with `E_CONFIG` naming both values and SHALL write nothing.

#### Scenario: A flag against the config
- **WHEN** the config records `parity.interface: state`, declared earlier, and `ds2 parity prepare <run> --interface http` runs
- **THEN** it exits 2 with `E_CONFIG` naming `state` and `http`, and every file in the run keeps its sha256

### Requirement: Outcomes are state, and responses under HTTP
For each scenario the harness SHALL compare both systems' database state of at least the objects the change's seed names. Under the `http` interface it SHALL also compare the responses the action returns on each system. Under the `state` interface, status codes and message text SHALL NOT count as outcomes.

#### Scenario: Same data, different message text, database-only
- **WHEN** under the `state` interface both systems produce the same row changes but different response messages
- **THEN** the harness emits `same`

#### Scenario: A rejection is witnessed over HTTP
- **WHEN** under the `http` interface both systems leave the database untouched, and the legacy system answers 403 where the modernized one answers 200
- **THEN** the harness emits `failed`, naming the status difference

### Requirement: A difference needs a reason
Per scenario the harness SHALL emit: for a rule with a deliberate-difference check, `expected_diff` when it confirms each system shows its own declared behavior, else `failed`. Otherwise: `failed` when the rule's check rejects; `same` when every compared outcome matches after normalization; `meets` when they differ and the rule's check accepts; and `failed`, naming the first difference, for any other difference.

#### Scenario: An unchecked response difference fails
- **WHEN** under the `http` interface the databases match, the bodies differ, and the rule has no check
- **THEN** the harness emits `failed` and names the first differing response field

#### Scenario: A checked difference meets
- **WHEN** the databases match, the page contents differ, and RULE-005's check accepts equal counts
- **THEN** the harness emits `meets` for RULE-005

#### Scenario: A deliberate difference must show on both sides
- **WHEN** RULE-021 has a deliberate-difference check, and the modernized system answers 500 instead of its declared 422
- **THEN** the harness emits `failed` for RULE-021, naming the check's reason

#### Scenario: A check can fail matching outcomes
- **WHEN** RULE-010's normalized outcomes match, and its check, which sees the raw values, finds the modernized comment's `createdAt` and `updatedAt` a minute apart
- **THEN** the harness emits `failed` for RULE-010, naming the check's reason

### Requirement: Every scenario starts from the seed on both systems
Before each scenario the harness SHALL apply the change's `parity/seed.sql` to both systems through the seed adapter, then perform the scenario's action on the legacy system and then on the modernized one, then read both systems' state, so no scenario inherits another's changes.

#### Scenario: A diverging scenario does not leak
- **WHEN** scenario RULE-041 deletes rows only on the modernized system, and scenario RULE-042 follows it
- **THEN** RULE-042 starts with both systems holding exactly the seeded rows

#### Scenario: The legacy system is acted on
- **WHEN** the harness runs one scenario
- **THEN** the action adapter is called once for the legacy system and once for the modernized system, in that order, with the same scenario

### Requirement: The action knows its system and answers over HTTP
The harness SHALL tell the action adapter which system it acts on. Under the `http` interface it SHALL also give the adapter a client bound to that system's base URL, with cookies cleared before each scenario. An action that returns no response under `http` SHALL be a setup error.

#### Scenario: The side is explicit
- **WHEN** an action must sign a token differently for the legacy and the modernized system
- **THEN** it receives `legacy` or `modernized` as an argument and needs no inspection of URLs

#### Scenario: A silent HTTP action is refused
- **WHEN** under the `http` interface RULE-028's action returns no response
- **THEN** the harness exits 2 naming RULE-028 and prints no verdicts

### Requirement: Volatile values are normalized before comparison
Before comparing, the harness SHALL replace in responses and state: values under timestamp keys (`created_at`, `updated_at`, `createdAt`, `updatedAt`, case-insensitively) with a placeholder; bcrypt hashes with a placeholder that keeps their cost; JWT-shaped strings with a placeholder; and values under any extra keys the normalize adapter declares.

#### Scenario: Salts differ, cost is kept
- **WHEN** both systems store a bcrypt hash of the same password at cost 12 with different salts
- **THEN** the normalized values are equal

#### Scenario: A cost change is a difference
- **WHEN** the legacy hash has cost 12 and the modernized hash has cost 10
- **THEN** the normalized values differ and the scenario is `failed` unless a check accepts it

### Requirement: The harness reports by exit code
The harness SHALL print verdicts as `{"verdicts": [...]}` on stdout and a summary on stderr, and SHALL exit 0 when no verdict is `failed` and 1 when any is; on a setup error it SHALL exit 2 and print no verdicts. Setup errors: an unfilled seam, an unreachable base URL, a missing base-URL variable, an unreadable scenario or seed file.

#### Scenario: A failed verdict exits 1
- **WHEN** one of three scenarios is `failed`
- **THEN** the harness prints three verdicts and exits 1

#### Scenario: An unfilled seam exits 2
- **WHEN** the seed adapter is still the shipped stub
- **THEN** the harness exits 2 naming the seed adapter, and stdout is empty

### Requirement: An unedited harness set is upgraded
`ds2 parity prepare` SHALL replace the harness and each stub adapter when the harness and every adapter on disk is byte-identical to a template ds2 has shipped. Otherwise it SHALL keep them all, and SHALL warn `W_PARITY_HARNESS_KEPT` naming each edited file unless the harness is already the current template for the workspace's interface. Absent adapter files SHALL be written in every case.

#### Scenario: A stub harness from an earlier ds2 is upgraded
- **WHEN** a run holds the harness and adapters exactly as an earlier ds2 wrote them, and `ds2 parity prepare <run> --interface http` runs
- **THEN** the harness and the stub adapters are replaced with the HTTP templates and listed as written

#### Scenario: Filled adapters keep an older harness
- **WHEN** a run holds the harness an earlier ds2 shipped and an `adapters/act.py` the port team filled in
- **THEN** the harness and every adapter keep their sha256, absent adapter files are written, and the command warns `W_PARITY_HARNESS_KEPT` naming `adapters/act.py`

#### Scenario: Filled adapters under the current harness raise no warning
- **WHEN** a run holds the current HTTP harness, its config declares `http`, and the port team filled in every adapter
- **THEN** every file keeps its sha256, they are listed as kept, and the command reports no `W_PARITY_HARNESS_KEPT`

### Requirement: Prepare exits 1 when it warns
`ds2 parity prepare` SHALL exit 1 when it reports any warning and no error, 2 on an error, and 0 otherwise.

#### Scenario: A kept harness is visible to scripts
- **WHEN** `ds2 parity prepare <run>` keeps an edited harness set
- **THEN** it exits 1 with `W_PARITY_HARNESS_KEPT`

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
