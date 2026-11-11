# drafted-acts Specification

## Purpose
The act of a rule as data: the HTTP steps that trigger the rule, drafted by the runner from the rule card and its cited lines, checked mechanically, and stored by ds2 so the harness can run the same act for parity, for the legacy-only check, and for the coverage and mutation guards.

## Requirements

### Requirement: Acts are drafted on request
`ds2 acts draft <run>` SHALL ask the runner for one act per confirmed rule of the run's catalog and write the result to `<run>/analysis/acts.json`. It SHALL be a command of its own: `ds2 run`, `extract`, `group`, `propose` and `resume` SHALL never draft acts. It SHALL use the run's recorded runner and model unless `-r` or `-m` is given, and SHALL record its invocation, calls and findings in the run's state like a stage command.

#### Scenario: A finished extraction gets its acts
- **WHEN** `ds2 acts draft <run> --json` runs over a run whose catalog holds 12 confirmed rules and the runner answers every call
- **THEN** `analysis/acts.json` holds 12 entries keyed `RULE-001`…`RULE-012`, the payload reports `drafted: 12`, and `state.json` gains one invocation record for `acts draft`

#### Scenario: A full run drafts nothing
- **WHEN** `ds2 run <source>` completes all three stages
- **THEN** the journal holds no call of the act-drafting template and `analysis/acts.json` does not exist

### Requirement: Drafting needs a completed catalog
`ds2 acts draft` SHALL refuse a run whose catalog is a mid-run checkpoint, or that has no catalog, before any runner call and before writing any file.

#### Scenario: A checkpoint is refused
- **WHEN** `ds2 acts draft <run>` runs while `analysis/rules_result.json` carries `partial: true`
- **THEN** it exits 2 with `E_EXTRACT_PARTIAL`, spends no call, and writes nothing

### Requirement: Drafting calls are batched, read-only and journaled
Rules SHALL be drafted in catalog order in batches of `acts.batch_size` (default 6, between 1 and 16), one runner call per batch. Each call SHALL be read-only in the legacy source, SHALL carry each rule's card and cited lines inside fences named as data, SHALL be schema-validated with the usual repairs, and SHALL be journaled, so repeating the command over an unchanged catalog spends no call.

#### Scenario: Thirteen rules take three calls
- **WHEN** `ds2 acts draft <run>` runs over 13 confirmed rules with the default batch size
- **THEN** the journal gains three calls of the act-drafting template

#### Scenario: A second draft replays
- **WHEN** `ds2 acts draft <run>` runs again with the catalog, runner and model unchanged
- **THEN** the invocation records 0 calls and `analysis/acts.json` keeps its sha256

### Requirement: An act is ordered HTTP steps
A drafted act SHALL hold between 1 and 12 steps. Each step SHALL have an id unique in the act, a method, a path, optionally a JSON body or a text body and headers, optionally captures that name values taken from its response (status, a body field, a header), and a flag saying whether its response is one the rule is about. A later step SHALL be able to use a captured value by name in its path, body and headers. At least one step SHALL be flagged for comparison.

#### Scenario: A token flows from one step to the next
- **WHEN** an act's first step registers a user and captures `token` from `body.user.token`, and its second step sends header `Authorization: Token {{token}}`
- **THEN** `analysis/acts.json` stores both steps in order with the capture and the reference as written

### Requirement: An act restates the rule's outcome as checks
A drafted act SHALL carry up to 8 expectations that restate the rule's THEN as checks over the act's own outcome: each names a location (a step's status, a field of its body, one of its headers, or a field of the state read after the act), one operator of `equals`, `in`, `exists`, `absent`, `contains`, and a value where the operator needs one. An act with no expectation SHALL be accepted.

#### Scenario: A rejection rule becomes a status check
- **WHEN** RULE-018's THEN says a duplicate email is rejected with 422, and its act flags step `by_email`
- **THEN** the stored act holds an expectation at `by_email.status` with operator `equals` and value 422

### Requirement: An act carries input cases
A drafted act SHALL be able to declare named parameters with default values, used in its steps by name, and up to 6 cases, each with an id unique in the act, a one-line reason, values for some of those parameters, and its own expectations. The runner SHALL be asked for cases at the boundaries of the rule's conditions and for each of the card's edge cases. A JSON value that is exactly one parameter reference SHALL take the parameter's JSON type. Cases SHALL be drafted, not randomly generated.

#### Scenario: A length limit gets its boundary cases
- **WHEN** RULE-031 says a title longer than 100 characters is rejected, and its act posts `{"title": "{{title}}"}`
- **THEN** the stored act holds cases with a 100-character and a 101-character `title`, the first expecting status 201 and the second 422

#### Scenario: A numeric parameter stays a number
- **WHEN** a step's JSON holds `"limit": "{{limit}}"` and a case sets `limit` to 0
- **THEN** the request performed for that case carries `"limit": 0`

### Requirement: An act names one mutation of its cited lines
A drafted act SHALL carry at most one mutation: a file, a line number, the exact text to replace on that line, and its replacement, chosen so that the rule's condition is reversed or removed. A rule with no condition to mutate SHALL carry no mutation and a one-line reason.

#### Scenario: A comparison is flipped
- **WHEN** RULE-018 cites `conduit/user/views.py:40-47` and line 42 reads `if user is not None:`
- **THEN** its act holds a mutation naming that file, line 42, text `is not None`, replacement `is None`

### Requirement: Drafted requests stay inside the system under test
ds2 SHALL reject a drafted act in which any step's path does not start with `/`, starts with `//`, or holds a scheme, a host, a control character or a backslash; one whose expectation names no step of the act, or whose capture reads none of status, body and headers; and one whose stored form exceeds 16 KB. A rejected act SHALL NOT be stored; the rule SHALL be reported `W_ACT_REJECTED` with the reason, and the other acts of the same reply SHALL be kept.

#### Scenario: An absolute URL is rejected
- **WHEN** a reply's act for RULE-007 holds a step with path `https://example.test/api/users` and its acts for five other rules are well formed
- **THEN** `analysis/acts.json` holds the five acts and no entry for RULE-007, and the command reports `W_ACT_REJECTED [RULE-007]`

### Requirement: A mutation must match the cited source
ds2 SHALL keep a drafted mutation only when its file resolves inside the legacy root, its line lies in the rule's citation or one of its other sightings, its text occurs exactly once on that line of the legacy file, and its replacement differs. Otherwise the mutation SHALL be dropped, the act kept, and `W_ACT_MUTANT_DROPPED` reported with the reason.

#### Scenario: A mutation outside the citation is dropped
- **WHEN** RULE-018 cites `conduit/user/views.py:40-47` and its drafted mutation names line 90 of that file
- **THEN** the stored act for RULE-018 has its steps and expectations and no mutation, and the command reports `W_ACT_MUTANT_DROPPED [RULE-018]`

### Requirement: A rule may need a hand-written act
The runner SHALL be able to answer, for a rule, that its act cannot be expressed as HTTP steps, with a one-line reason. ds2 SHALL store that entry with no steps and report `W_ACT_HAND` naming the rule and the reason. A rule the reply omits, or whose call exhausted its repairs or was skipped for budget, SHALL get no entry and SHALL be reported `W_ACT_MISSING`.

#### Scenario: A forged token needs a hand
- **WHEN** the runner answers that RULE-028 needs a token signed with the server's secret
- **THEN** the entry for RULE-028 holds no steps and that reason, and the command exits 1 with `W_ACT_HAND [RULE-028]`

#### Scenario: An exhausted call leaves a gap
- **WHEN** one of three drafting calls returns no valid reply after its repairs
- **THEN** the acts of the other two calls are stored, each rule of the failed batch is reported `W_ACT_MISSING`, and the command exits 1

### Requirement: Drafting stops resumable when the runner is unavailable
When the runner cannot reach its model during `ds2 acts draft`, the command SHALL exit 2 with the runner's finding, journal nothing for the unanswered call, and write the acts already answered. Running the command again SHALL replay the answered calls and spend calls only for the rest.

#### Scenario: An outage after the first batch
- **WHEN** the first of three drafting calls is answered and the runner then returns a rate-limit error on every attempt
- **THEN** the command exits 2 with `E_RUNNER_UNAVAILABLE`, and a later `ds2 acts draft <run>` records two calls and stores all three batches

### Requirement: The acts store records what it was drafted for
`analysis/acts.json` SHALL name the run id and the interface `http`, and hold one entry per rule key. The file SHALL be rewritten whole, atomically, by every `ds2 acts draft`, from the journaled replies and the mechanical checks alone, so a hand edit of it does not survive a re-draft.

#### Scenario: The store is regenerated
- **WHEN** `analysis/acts.json` is edited by hand and `ds2 acts draft <run>` runs again with nothing else changed
- **THEN** the file is byte-identical to the one the first draft wrote, and no call is spent

### Requirement: Drafting writes the run-level check set
`ds2 acts draft` SHALL write `<run>/analysis/legacy-check/parity/` with `scenarios.json` (one scenario per confirmed rule, in the shape and with the hashes a change's scenario file has), `acts.json` (the stored acts), and `seed.sql` (from every data object of the catalog), and SHALL install the `http` harness set into the run under the rule that keeps an edited set. No change directory is needed.

#### Scenario: A declared state interface keeps its harness set
- **WHEN** the workspace config declares `parity.interface: state` and `ds2 acts draft <run>` completes
- **THEN** the acts store and the check set are written, the harness set is left as it is, and the command reports `W_ACTS_IGNORED`

#### Scenario: The check set exists before propose
- **WHEN** `ds2 acts draft <run>` completes over a run whose propose stage is pending
- **THEN** `analysis/legacy-check/parity/scenarios.json`, `acts.json` and `seed.sql` exist and `.derive-spec/parity/harness.py` is the `http` harness

### Requirement: A reference is provided before it is used
ds2 SHALL reject a drafted act in which a `{{name}}` in a step's path, headers or body is neither a parameter the act declares nor a value captured by an earlier step. The rule SHALL be reported `W_ACT_REJECTED` with the step and the name, and the other acts of the same reply SHALL be kept.

#### Scenario: A token nobody captured
- **WHEN** an act's second step sends `Authorization: Token {{tok}}` and its first step captures nothing
- **THEN** the act is not stored and the command reports `W_ACT_REJECTED` naming the step and `tok`

#### Scenario: A capture used before it exists
- **WHEN** step `a` uses `{{token}}` and step `b`, which comes after it, captures `token`
- **THEN** the act is rejected naming step `a` and `token`

#### Scenario: A parameter is always available
- **WHEN** a step uses `{{title}}` and the act declares the parameter `title`
- **THEN** the act is stored

### Requirement: Expected values are literal
ds2 SHALL reject a drafted act whose expected values, in the act or in any of its cases and at any depth, contain `{{`, reporting `W_ACT_REJECTED` with the expectation's location.

#### Scenario: An expectation that echoes a parameter
- **WHEN** an act expects `cors_login.headers.access-control-allow-origin` to equal `{{origin}}`
- **THEN** the act is not stored and the command reports `W_ACT_REJECTED` naming that location

### Requirement: Stored acts follow the current checks
Because `analysis/acts.json` is rebuilt from the journaled replies on every `ds2 acts draft`, a run drafted before a check existed SHALL have that check applied by its next `ds2 acts draft`, with no runner call spent on the acts.

#### Scenario: An older run is re-checked for free
- **WHEN** a run's stored acts include one using an uncaptured name, and `ds2 acts draft <run>` runs again
- **THEN** that act is removed with `W_ACT_REJECTED`, the other acts keep their entries, and no act-drafting call is spent
