# Spec Delta

## ADDED Requirements

### Requirement: The parity interface is declared once
`ds2 parity prepare <run|target> --interface http|state` SHALL record the interface as `parity.interface` in that workspace's `openspec/config.yaml`, with the names of the environment variables that hold the two base URLs for `http`, and SHALL generate the harness for it. A later prepare without the flag SHALL use the recorded interface. A run that declares none SHALL be `state`; a target that declares none SHALL use its run's declaration. Without the flag, no `interface` key SHALL be written.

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

## MODIFIED Requirements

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

### Requirement: Parity status warns what is missing
`ds2 parity status` SHALL report, per gate-passed change, rules with and without
verdicts, SHALL warn `W_PARITY_MISSING` for rules without (exiting 1 when any), and
SHALL name the first implementable change. A run's `openspec/config.yaml` SHALL gain
each missing parity key (harness path, run command, connection profiles, per-package
selection rule, and a declared interface with its base-URL variable names) as appended
text, keeping existing keys, edits, and comments. A target's config SHALL gain only a
declared interface and its variable names.

#### Scenario: A fresh prepare reports everything missing
- **WHEN** `parity status` runs after `parity prepare` with no verdicts recorded
- **THEN** it warns `W_PARITY_MISSING` naming each change's uncovered rules and exits 1

#### Scenario: An edited config keeps its edits
- **WHEN** `parity prepare` runs over a workspace whose `config.yaml` was hand-edited
- **THEN** the file keeps its edits and gains only the missing parity keys

#### Scenario: A comment survives
- **WHEN** `parity prepare --interface http` runs over a config whose `parity` block carries a comment line and no `interface` key
- **THEN** the comment line is unchanged and the block gains `interface: http`

### Requirement: Prepare over a target regenerates scenario files
`ds2 parity prepare <target>` SHALL rewrite only `parity/scenarios.json` of each active `legacy-port` change in the target, from its acceptance entries, recording `tests/acceptance.md` as the source and each scenario's hash. It SHALL apply the harness upgrade rule to the target's `.derive-spec/parity/`, SHALL write the target's `openspec/config.yaml` only when `--interface` is given, and SHALL leave acceptance files, seeds, specs, and archived changes untouched.

#### Scenario: A correction reaches the harness input
- **WHEN** the operator corrects RULE-001's `Then:` line and runs `ds2 parity prepare <target>`
- **THEN** the change's `parity/scenarios.json` carries the corrected expectation and the new hash, and its `parity/seed.sql` and `tests/acceptance.md` keep their sha256

#### Scenario: A target's config keeps its own text
- **WHEN** `ds2 parity prepare <target>` runs without `--interface` over a target whose config has no `parity` block
- **THEN** the target's `openspec/config.yaml` keeps its sha256

#### Scenario: A target's stub harness is upgraded
- **WHEN** a target holds the harness and adapters exactly as handoff exported them, and `ds2 parity prepare <target> --interface http` runs
- **THEN** the target's harness becomes the HTTP harness, the target's `openspec/config.yaml` records `parity.interface: http`, and the run's files keep their sha256

## REMOVED Requirements

### Requirement: Outcomes are database state
**Reason**: A rejected request changes no rows, so a database-only outcome cannot witness rules that answer with a status. The real Go port compared responses for that reason.
**Migration**: Replaced by "Outcomes are state, and responses under HTTP". The `state` interface keeps the old behavior, including its scenario.
