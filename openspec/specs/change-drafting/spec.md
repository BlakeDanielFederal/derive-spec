# change-drafting Specification

## Purpose
Governs the propose stage: which groups get drafted, when a drafted change passes its gate,
what the stage may write into the run's openspec workspace, and which disposition steering
every draft and repair receives.

## Requirements

### Requirement: Only the named group is drafted
`ds2 propose <out> --only <slug>` SHALL draft (or, with `--redraft`, redraft) only that group's change. It SHALL keep every other recorded change and the propose stage's status as they were, and SHALL refuse a slug that GROUPINGS.json does not hold with `E_CONFIG`, exit 2, writing nothing.

#### Scenario: Repairing one change of two
- **WHEN** a run has two gate-passed changes and `ds2 propose <out> --only payroll-guards --resume` runs
- **THEN** `state.json` still lists both changes, and the other change's record is unchanged

#### Scenario: A mistyped slug
- **WHEN** `ds2 propose <out> --only no-such-group --resume` runs
- **THEN** it exits 2 with `E_CONFIG` naming `no-such-group`, and `state.json` keeps its sha256

#### Scenario: Drafting one group of an unproposed run
- **WHEN** `ds2 propose <out> --only payroll-guards` runs before the propose stage is done
- **THEN** the propose stage is still not done, and `ds2 resume <out>` drafts the remaining groups

### Requirement: The gate needs every artifact
A drafted change SHALL be `gate-passed` only when every artifact its schema defines exists with non-blank content, and `openspec validate --strict` and the capability-coverage check both pass.

#### Scenario: Design skipped by the call budget
- **WHEN** the call budget runs out after a change's proposal and specs are written
- **THEN** the change is `gate-failed`, and its issues name `design` and `tasks` as missing

#### Scenario: A blank design draft
- **WHEN** every design reply for a change is `{"content": "   "}`
- **THEN** the change is `gate-failed`, and no blank `design.md` is written

### Requirement: Drafting problems are reported
An artifact skipped because a budget ran out SHALL be reported `W_BUDGET_TRUNCATED`, and an artifact with no usable draft `E_RUNNER_FAILED`. Each SHALL name the change and the artifact, and SHALL stay in the change's recorded issues after the gate runs.

#### Scenario: A budget stop surfaces
- **WHEN** a change's tasks artifact is skipped because `max_calls` was reached
- **THEN** `ds2 propose --json` prints `W_BUDGET_TRUNCATED` naming the change and `tasks`, and the change's recorded issues still name it after the gate

### Requirement: Drafting keeps the workspace config
When the propose stage writes the run's `openspec/config.yaml`, it SHALL keep every top-level key it does not own, including a `parity` block, with its value unchanged.

#### Scenario: Propose after declaring HTTP parity
- **WHEN** `ds2 parity prepare <run> --interface http` has run and `ds2 propose <run> --only payroll-guards --redraft` follows
- **THEN** `openspec/config.yaml` still holds `parity.interface: http`, and a later `ds2 parity prepare <run>` installs the HTTP harness

### Requirement: Every draft gets the same steering
Every draft and gate-repair prompt for an artifact SHALL carry the same disposition steering for that artifact: out-of-scope entries for the proposal, and intended decisions and open questions for the design.

#### Scenario: A repaired proposal keeps its out-of-scope entry
- **WHEN** RULE-004 has a recorded `skip` and the change's first proposal fails capability coverage
- **THEN** the proposal repair prompt holds RULE-004's out-of-scope entry with its recorded reason

### Requirement: A group whose rules are all skipped is not drafted
A group whose every rule has a latest `skip` disposition SHALL get no change. The propose payload and PIPELINE_REPORT.md SHALL list it as out of scope, and it SHALL NOT count as gate-failed.

#### Scenario: Every rule skipped
- **WHEN** both rules of group `legacy-printing` have a latest `skip` disposition and `ds2 propose <out>` runs
- **THEN** no `openspec/changes/derive-legacy-printing/` is created, the payload lists `legacy-printing` as out of scope, and the exit code is not raised by it

### Requirement: Drafting prompts carry the workspace's context and rules
Every drafting and gate-repair prompt SHALL carry the `context` of the run's `openspec/config.yaml` and the rules that config lists for the artifact being drafted, as `openspec instructions` reports them.

#### Scenario: A context set in the run config
- **WHEN** the run config's `openspec.context` says `Payroll runs on a 4-4-5 calendar` and `ds2 propose <out>` drafts a proposal
- **THEN** the proposal prompt holds that sentence and the config's proposal rules

#### Scenario: Specs rules reach the specs draft
- **WHEN** the workspace config lists rules under `specs`
- **THEN** every specs draft and specs repair prompt holds each of those rules

### Requirement: Requirement names end with their rule keys
The specs drafting prompt SHALL require every requirement name to end with its rule keys in parentheses, as `(RULE-017)` or `(RULE-017, RULE-039)`. A drafted change whose spec holds a requirement name that does not end with keys of the change's rules SHALL fail its gate, with an issue naming the requirement.

#### Scenario: A key in the middle of a name
- **WHEN** a specs draft names a requirement `Overtime (RULE-007) is paid at 1.5x`
- **THEN** the gate fails with an issue naming that requirement, and the specs repair prompt names the fix

#### Scenario: A key from another change
- **WHEN** a requirement name ends with `(RULE-099)` and RULE-099 belongs to another group
- **THEN** the gate fails with an issue naming the requirement and `RULE-099`

### Requirement: Drafted tasks are test-first per key

The tasks drafting prompt and ds2's `tasks` rules SHALL require, for every rule key of the change, a task group that first writes the failing tests named in `tests/test-plan.md` for that key's scenarios, then implements, then records each row `green` with its proof command and runs the parity harness for the change. A drafted `tasks.md` SHALL name `tests/test-plan.md`.

#### Scenario: A drafted change orders tests before code
- **WHEN** `ds2 propose` drafts `tasks.md` for a change holding RULE-032 and RULE-033
- **THEN** each rule's task group opens with a task writing its ledger rows' tests red, followed by an implementation task, followed by a task recording `green` with a proof command, and the file names `tests/test-plan.md`

#### Scenario: Existing drafts are not re-spent
- **WHEN** a run whose propose stage is done is resumed after this change
- **THEN** no drafting call is made and its `tasks.md` files keep their sha256

### Requirement: Acceptance entries and ledger rows share their anchor

Where a drafting prompt's rule card carries an anchor, the card block SHALL show it as `anchor: <text>` after the citation, fenced like the rest of the card.

#### Scenario: The anchor reaches the drafter
- **WHEN** a rule with anchor `update_user` is drafted
- **THEN** the specs, design and tasks prompts' `RULE` fence for it holds `anchor: update_user` on the line after `citation:`

### Requirement: Drafted requirements carry a legacy line per key
When ds2 writes a specs draft, it SHALL place one `**Legacy**:` line per key a requirement's name ends with, under the requirement's description and before its first scenario. The line SHALL name the rule's citation, its anchor when it has one, and its other cited ranges minus repeats of the citation, taken from the catalog and never from the draft. A key the change does not hold SHALL get no line, and a draft's own `**Legacy**:` lines SHALL be replaced.

#### Scenario: A rule with an anchor and another sighting
- **WHEN** a specs draft holds a requirement ending `(RULE-012)`, and RULE-012 cites `conduit/user/views.py:63-64` with anchor `update_user` and also cites `conduit/user/views.py:57-66`
- **THEN** the written spec holds ``**Legacy**: RULE-012 — `conduit/user/views.py:63-64` in `update_user`; also cited `conduit/user/views.py:57-66` `` between that requirement's description and its first scenario

#### Scenario: Two keys give two lines
- **WHEN** a requirement name ends with `(RULE-017, RULE-039)`
- **THEN** the written spec holds a `**Legacy**: RULE-017` line and then a `**Legacy**: RULE-039` line under that requirement, each followed by a blank line

#### Scenario: A repeated sighting is dropped
- **WHEN** RULE-005 cites `conduit/articles/views.py:118-120` and lists the same range as its only other sighting
- **THEN** RULE-005's line ends after its anchor, with no `also cited` part

#### Scenario: A module-level rule has no anchor part
- **WHEN** a rule's card has no anchor
- **THEN** its line holds the key and the backticked citation with no `in` part

#### Scenario: The drafter's own line does not survive
- **WHEN** a specs draft already holds a `**Legacy**:` line naming a range the catalog does not cite for that key
- **THEN** the written spec holds only ds2's line for that key

#### Scenario: The line is not requirement text
- **WHEN** a requirement whose description is 480 characters long gains its legacy line
- **THEN** `openspec validate <change> --strict` passes and the change's gate passes

### Requirement: Legacy lines change no drafting call
Every copy of a spec embedded in a drafting prompt SHALL leave out its `**Legacy**:` lines, so each drafting call's prompt and call key are the same as for a spec without them. A redrafted change SHALL replay every drafting call the journal holds for its prompts.

#### Scenario: The tasks prompt sees the spec as drafted
- **WHEN** `tasks.md` is drafted for a change whose written spec holds legacy lines
- **THEN** the tasks prompt's `SPECS` fence holds no `**Legacy**:` line, and the tasks call key equals the key of the same draft without legacy lines

#### Scenario: A redraft backfills the lines for free
- **WHEN** `ds2 propose <run> --only <slug> --redraft` runs over a run proposed before this change, with no disposition recorded since
- **THEN** no runner call is made, the change passes its gate again, and its spec holds a legacy line per key

#### Scenario: A finished run is not rewritten
- **WHEN** a run whose propose stage is done is resumed after this change
- **THEN** no drafting call is made and every spec file keeps its sha256
