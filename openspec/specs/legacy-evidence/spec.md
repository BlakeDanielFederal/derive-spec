# legacy-evidence Specification

## Purpose
Evidence about a rule gathered by running its act on the legacy system alone: whether legacy does what the rule's THEN says, whether the act executes the lines the rule cites, and whether the act's outcome moves when those lines are mutated — produced by the project's runtime through the generated harness, and recorded and reported by ds2 without ds2 ever running legacy.

## Requirements

### Requirement: The harness can run on legacy alone
`harness.py <dir> --legacy-only` SHALL, per scenario of `<dir>/parity/scenarios.json`, apply the seed to the legacy system, perform the scenario's act on it, read its state, and print `{"evidence": [...]}` on stdout instead of verdicts. It SHALL need no modernized system and no modernized URL. `<dir>` SHALL be a change directory or the run-level check set.

#### Scenario: No port is needed
- **WHEN** `python .derive-spec/parity/harness.py analysis/legacy-check --legacy-only` runs with `DS2_PARITY_LEGACY_URL` set and `DS2_PARITY_MODERN_URL` unset
- **THEN** it prints one `legacy` evidence entry per scenario and no verdict

### Requirement: The legacy outcome is checked against the act's expectations
Under `--legacy-only` the harness SHALL evaluate each expectation of a drafted act against the legacy outcome and emit a `legacy` entry with result `holds` when every expectation passes, `contradicts` naming the first failing expectation with its expected and observed values, `unchecked` when the act has no expectation, is hand-written, or no act could run for the key (the reason then says so, and the run continues), and `broken` when the act could not run to its end.

#### Scenario: Legacy disagrees with the rule
- **WHEN** RULE-018 expects `by_email.status` to equal 422 and legacy answers 500
- **THEN** the entry for RULE-018 has result `contradicts` and a reason naming `by_email.status`, 422 and 500

#### Scenario: A missing capture breaks the act
- **WHEN** an act's second step uses `{{token}}` and the first step's response has no `body.user.token`
- **THEN** the entry has result `broken` and a reason naming the capture `token`

### Requirement: Every case of an act is run
In every evidence mode the harness SHALL run the act once with its default parameters and once per case, seeding before each. The `legacy` entry SHALL carry a result per case and one overall result: `broken` if any is, else `contradicts` if any is, else `holds` if any is, else `unchecked`. The `coverage` entry SHALL hold the union of lines over all of them, and a mutant SHALL be `killed` when the outcome of the default run or of any case differs.

#### Scenario: Only the boundary case contradicts
- **WHEN** RULE-031's default run and its 100-character case hold, and its 101-character case expects 422 and legacy answers 201
- **THEN** the entry for RULE-031 is `contradicts`, naming the 101-character case, its expectation, 422 and 201

#### Scenario: A case kills the mutant
- **WHEN** a mutant leaves the default run's outcome equal and changes the 101-character case's status
- **THEN** the `mutation` entry is `killed`

### Requirement: The coverage guard reports the lines an act ran
With `--coverage` the harness SHALL call the trace adapter before and after each act on legacy and emit a `coverage` entry holding, per legacy file the rule cites, the line numbers the adapter reports executed during that act. A trace adapter that is not filled in SHALL be a setup error.

#### Scenario: Executed lines are reported per cited file
- **WHEN** `harness.py <dir> --coverage` runs RULE-018, which cites `conduit/user/views.py:40-47`, and the trace adapter reports lines 38–44 of that file and lines of two other files
- **THEN** the `coverage` entry for RULE-018 lists lines 38–44 of `conduit/user/views.py` and no other file

#### Scenario: An unfilled trace adapter stops the run
- **WHEN** `harness.py <dir> --coverage` runs with the shipped trace adapter
- **THEN** it exits 2 naming the trace adapter and prints no evidence

### Requirement: An act must reach its rule's cited lines
On recording a `coverage` entry, ds2 SHALL resolve the rule's citation with the citation rule every other command uses and store result `reached` when at least one executed line lies in the cited range, else `missed`, together with the count of cited lines executed and the size of the range. `ds2 acts status` SHALL warn `W_ACT_UNREACHED` for each current `missed` entry.

#### Scenario: An act that stops at the auth check
- **WHEN** RULE-028 cites `conduit/user/views.py:60-66` and its recorded coverage lists only lines 12–20 of that file
- **THEN** the stored entry is `missed` with 0 of 7 lines, and `ds2 acts status <run>` reports `W_ACT_UNREACHED [RULE-028]`

### Requirement: The mutation guard runs the act on mutated legacy
With `--mutants` the harness SHALL, for each act that names a mutation: run the act on legacy; replace the named text on the named line of the file under `DS2_PARITY_LEGACY_SRC`; call the mutate adapter to reload legacy; seed and run the act again; and emit a `mutation` entry `killed` when the two normalized outcomes differ and `survived` when they are equal. An act without a mutation SHALL get no entry.

#### Scenario: The outcome moves
- **WHEN** RULE-018's mutation turns `is not None` into `is None` and the act's flagged response changes from 422 to 201
- **THEN** the `mutation` entry for RULE-018 is `killed`

#### Scenario: The outcome does not move
- **WHEN** an act's responses and state are equal before and after its rule's mutation
- **THEN** the entry is `survived`, and after recording `ds2 acts status <run>` reports `W_ACT_SURVIVED` for the rule

### Requirement: A mutant that cannot run is invalid
The harness SHALL emit `invalid`, and neither `killed` nor `survived`, when the named line no longer holds the named text exactly once, when the reload adapter fails with the mutant applied, or when legacy does not answer after the reload. An adapter that is not filled in SHALL stay a setup error. `ds2 acts status` SHALL count `invalid` entries and SHALL NOT warn `W_ACT_SURVIVED` for them.

#### Scenario: The source moved under the mutation
- **WHEN** line 42 of the file under `DS2_PARITY_LEGACY_SRC` no longer contains `is not None`
- **THEN** the entry for that rule is `invalid` with a reason naming the file and line, and the file is unchanged

#### Scenario: A mutant that stops legacy from starting
- **WHEN** legacy does not answer its probe after the reload
- **THEN** the entry is `invalid`, the file is restored, and legacy is reloaded again before the next scenario

### Requirement: A mutated file is always restored
The harness SHALL restore the mutated file's original bytes after each mutant, also when the act or the reload raises, and SHALL verify the file's sha256 equals the one it had before. A file it cannot restore SHALL stop the run with exit 2 naming the file. `--mutants` without `DS2_PARITY_LEGACY_SRC` naming an existing directory SHALL be a setup error before any file is changed.

#### Scenario: A crashing act still restores
- **WHEN** the act raises a connection error while a mutant is applied
- **THEN** the file's sha256 after the run equals its sha256 before, and the entry for that rule is `invalid`

#### Scenario: No source directory, no mutation
- **WHEN** `harness.py <dir> --mutants` runs with `DS2_PARITY_LEGACY_SRC` unset
- **THEN** it exits 2 naming the variable and changes no file

### Requirement: The evidence run reports by exit code
A harness run with `--legacy-only`, `--coverage` or `--mutants` SHALL exit 0 when no entry is `contradicts`, `broken` or `survived`, 1 when one is, and 2 on a setup error, in which case it SHALL print no evidence. `--coverage` and `--mutants` SHALL imply `--legacy-only`.

#### Scenario: A contradiction exits 1
- **WHEN** an evidence run produces one `contradicts` entry and nine `holds`
- **THEN** it prints all ten entries and exits 1

### Requirement: Evidence is recorded, not produced, by the CLI
`ds2 acts record --stdin <run|target>` SHALL validate each entry's key against the run's rules (or, for a handed-off run, its reconciled keys) and append valid entries with run id and date to `<run>/.derive-spec/evidence.json`, an append-only store. An unknown key SHALL be `E_ACTS_UNKNOWN` and SHALL NOT be recorded. ds2 SHALL NOT run the harness, start legacy, or edit legacy files.

#### Scenario: A holds entry lands on its rule
- **WHEN** `ds2 acts record --stdin <run>` reads a `legacy` entry `holds` for RULE-007
- **THEN** the store gains a record naming RULE-007, `legacy`, `holds`, the entry's scenario hash and act hash, run id and date, and the command exits 0

#### Scenario: An unknown rule is refused
- **WHEN** the input names RULE-999, which the run does not have
- **THEN** the command exits 2 with `E_ACTS_UNKNOWN [RULE-999]` and records the other valid entries

### Requirement: Evidence entries use a fixed vocabulary
An entry's kind SHALL be `legacy`, `coverage` or `mutation`. A `legacy` result SHALL be `holds`, `contradicts`, `unchecked` or `broken`; a `mutation` result `killed`, `survived` or `invalid`; a `coverage` entry SHALL carry executed lines per file instead of a result. Anything else SHALL be `E_ACTS_VOCAB`, exit 2, and SHALL NOT be recorded.

#### Scenario: A verdict word is not evidence
- **WHEN** the input holds a `legacy` entry with result `same`
- **THEN** the command reports `E_ACTS_VOCAB` naming the rule and records nothing for it

### Requirement: Evidence counts only for the scenario and act it witnessed
Every evidence entry SHALL carry the hash of the scenario and the hash of the key's stored act entry (empty when it has none with steps), also when the key is performed by hand through `OVERRIDES`. The newest record per rule and kind SHALL count only while both equal the rule's current scenario hash and current act hash; otherwise `ds2 acts status` SHALL report it `W_EVIDENCE_STALE` and treat the kind as missing.

#### Scenario: A re-drafted act makes its evidence stale
- **WHEN** RULE-018 has a recorded `killed` entry and a later `ds2 acts draft` stores a different act for RULE-018
- **THEN** `ds2 acts status <run>` reports `W_EVIDENCE_STALE [RULE-018]` and counts RULE-018's mutation evidence as missing

### Requirement: Acts status reports every rule
`ds2 acts status <run|target> [--json]` SHALL list per rule its act (`drafted`, `hand`, or `none`) and its current `legacy`, `coverage` and `mutation` results, with totals, and SHALL warn `W_LEGACY_CONTRADICTS` per current `contradicts` entry, `W_ACT_BROKEN` per `broken`, `W_ACT_UNREACHED`, `W_ACT_SURVIVED`, `W_EVIDENCE_STALE`, and one `W_EVIDENCE_MISSING` for the rules with a drafted act that lack a kind of evidence. It SHALL exit 1 when it warns and 0 otherwise.

#### Scenario: A contradiction is the headline
- **WHEN** RULE-018's current `legacy` entry is `contradicts`
- **THEN** `ds2 acts status <run> --json` lists RULE-018 with `legacy: contradicts` and its reason, reports `W_LEGACY_CONTRADICTS [RULE-018]`, and exits 1

#### Scenario: A run without acts is clean
- **WHEN** `ds2 acts status <run>` runs over a run with no acts store and no evidence store
- **THEN** every rule is listed with act `none`, no warning is reported, and the command exits 0

### Requirement: An unreadable evidence store is never overwritten
When `.derive-spec/evidence.json` exists and cannot be read as an evidence store, `ds2 acts record` SHALL refuse with `E_CONFIG` naming the file before validating input and write nothing, and `ds2 acts status` SHALL exit 2 with the same finding rather than report missing evidence.

#### Scenario: A truncated store refuses a record
- **WHEN** `evidence.json` holds half a JSON document and `ds2 acts record --stdin <run>` receives valid entries
- **THEN** the command exits 2 with `E_CONFIG`, and the file keeps its sha256

### Requirement: Observed legacy values stay local
Reasons that quote observed legacy values SHALL be stored only inside the run directory (the evidence store, and the report rendered from it) and shown only by ds2's status and report output for that run, each quoted value cut to 200 characters. The tracker's views SHALL carry result words only. No evidence entry, reason or observed value SHALL be placed in a runner prompt.

#### Scenario: A draft after evidence sends none of it
- **WHEN** the evidence store holds a `contradicts` reason quoting a legacy response, and `ds2 acts draft <run>` runs with a changed batch size
- **THEN** no rendered drafting prompt contains that reason or the quoted value

### Requirement: The legacy-only check needs no state reader unless an act reads state
Under `--legacy-only`, when no drafted act of the run has an expectation on `state.*` (in the act or a case), the harness SHALL read an absent or unfilled read adapter as an empty state and run. When one does, an unfilled read adapter SHALL stay a setup error naming the first such key. Parity mode SHALL still require the read adapter.

#### Scenario: Responses only, no reader
- **WHEN** `harness.py analysis/legacy-check --legacy-only` runs with the shipped `read_db.py`, and no act's expectations read `state.*`
- **THEN** it prints one `legacy` entry per scenario and exits 0 or 1

#### Scenario: An act reads state
- **WHEN** one act expects `state.users` and `read_db.py` is the shipped stub
- **THEN** the harness exits 2 naming that act's key and the read adapter, and prints no evidence

#### Scenario: Parity still needs the reader
- **WHEN** the harness runs in parity mode with the shipped `read_db.py`
- **THEN** it exits 2 naming the read adapter
