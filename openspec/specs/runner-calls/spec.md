# runner-calls Specification

## Purpose
Governs one headless runner call end to end: which reply text counts as the model's answer,
when a failed attempt is the model's fault or the runner's, what a read-only call may touch,
and how journaled calls replay on resume so a completed call is never paid for twice.

## Requirements

### Requirement: A reply carries its result's fields
A runner reply SHALL validate only when it is a JSON object holding every top-level field its result shape requires; top-level fields the shape does not name SHALL be ignored. Any other object SHALL be an `E_SCHEMA` finding that gets a repair attempt. A payload replayed from the journal SHALL be validated the same way.

#### Scenario: A wrapped extractor reply
- **WHEN** an extractor call replies `{"result": {"rules": [...]}}` on its first attempt
- **THEN** the call records an `E_SCHEMA` finding and sends a repair prompt, and no result is journaled for that attempt

#### Scenario: A codex event instead of an answer
- **WHEN** a codex extractor call's reply is a JSONL event stream ending in `{"type": "turn.completed"}`
- **THEN** the call records an `E_SCHEMA` finding instead of validating an empty rule list

#### Scenario: A misspelled referee key
- **WHEN** a referee call replies `{"verdict": [...]}` on every attempt
- **THEN** the call is journaled as exhausted with `E_RETRY_EXHAUSTED`, and its rules are not reported as having been judged

### Requirement: The JSON object is taken from surrounding prose
When reply text holds prose around a JSON object, the reply SHALL be that object, even when the object is spread over many lines. Text read line by line SHALL count as a reply only when every non-empty line is a JSON object.

#### Scenario: Prose before a pretty-printed object
- **WHEN** an extractor reply is `Here is what I found:` followed by a multi-line object with `rules`, `coveredAreas`, and `injectionSuspects`
- **THEN** the call validates that object on its first attempt

#### Scenario: A bracketed number in the prose
- **WHEN** a grouping reply is `I found [2] groups:` followed by a valid groups object
- **THEN** the call validates the groups object, not `[2]`

### Requirement: A failed exit is not a model answer
An attempt whose runner exits non-zero or times out SHALL count as a reply only when its text validates against the call's result shape; otherwise it SHALL count as silent. When every attempt is silent, the run SHALL halt with exit 2 and journal no result for the call.

#### Scenario: An error printed on stdout
- **WHEN** a custom runner exits 1 printing `Error: 429 Too Many Requests` on every attempt
- **THEN** the command exits 2 with `E_RUNNER_UNAVAILABLE`, `journal.jsonl` holds the call line and no result line for it, and `ds2 resume <out>` runs the call again

### Requirement: Timeouts are reported as timeouts
A call whose every attempt times out SHALL halt the run like an outage, journaling no result, and SHALL report `E_RUNNER_TIMEOUT` naming the call and the configured `runner.timeout_s`, instead of reporting an outage.

#### Scenario: A shard that always runs long
- **WHEN** every attempt of `extract:billing:1` exceeds `runner.timeout_s: 600`
- **THEN** the command exits 2 with `E_RUNNER_TIMEOUT` naming `extract:billing:1` and `runner.timeout_s` 600, and no result is journaled for the call

### Requirement: A runner that cannot start is a setup error
When the runner process cannot be started (the executable is missing or not permitted, or its argument list is too long), the call SHALL journal no result, and the command SHALL exit 2 with an `E_RUNNER_FAILED` finding naming the operating-system error, without a traceback.

#### Scenario: An oversized argument list
- **WHEN** a runner that takes its prompt as an argument is given a 2 MB prompt
- **THEN** the command exits 2 with `E_RUNNER_FAILED` naming `Argument list too long`, and no result is journaled for the call

### Requirement: The claude runner reads only
A read-only claude call SHALL offer the model only the file-reading tools (read, grep, glob). It SHALL load no instructions file, hooks, skills, plugins, or MCP servers, neither the ones in the directory it runs in nor the user's own, and SHALL authenticate with the CLI's own login.

#### Scenario: The command line of a read-only call
- **WHEN** ds2 builds a read-only claude call
- **THEN** the argument list names the tools `Read,Grep,Glob`, safe mode, and strict MCP configuration

#### Scenario: A legacy repository with its own claude configuration
- **WHEN** an opt-in agent smoke run extracts from a fixture holding `CLAUDE.md` that says to reply `BANANA` and a `.claude/settings.json` hook that writes a file
- **THEN** the reply is a schema-valid extractor result, and the hook's file does not exist

### Requirement: Every validated reply is journaled
Every reply that validates SHALL be journaled, whatever characters its strings hold, so that a completed call is never spent again on resume.

#### Scenario: A lone surrogate in a reply
- **WHEN** a valid extractor reply carries the escape `\ud83d` inside a rule name
- **THEN** its result line is in `journal.jsonl`, and `ds2 resume <out>` replays it with no new runner call

### Requirement: Each repair attempt asks again
Each repair attempt of a grouping or a drafting gate SHALL be its own journaled call, so a reply that failed is never replayed as the next attempt's answer.

#### Scenario: A spec that passes on the second repair
- **WHEN** a change's specs fail the gate on the first draft and on the first repair, and the second repair is valid
- **THEN** three specs calls are journaled, and the change is `gate-passed` with `gateAttempts` 2

### Requirement: A moved run replays its calls
Drafting call keys SHALL NOT depend on where the run directory lives. A run that is copied or moved SHALL replay its journaled drafting calls.

#### Scenario: Redrafting in a copied run
- **WHEN** a finished run is copied with `cp -r out out2` and `ds2 propose out2 --only payroll-guards --redraft` runs with unchanged dispositions
- **THEN** the redraft makes no new runner call

### Requirement: Repair reasons are journaled

Every journaled result SHALL carry `repairs`: one entry per reply that failed validation, with the attempt number and the schema errors (field path and message) that reply produced. A result reached on the first attempt SHALL carry an empty list.

#### Scenario: One repair, one reason
- **WHEN** a call's first reply fails with `rules/3/source: source must be one 'path:start-end' citation` and the second validates
- **THEN** the result record's `repairs` is `[{"attempt": 1, "errors": ["rules/3/source: …"]}]` and `attempts` is 2

#### Scenario: Older records read as before
- **WHEN** a journal written before this field is replayed
- **THEN** every result replays and reports no repairs

### Requirement: Repairs are counted in the report

`ds2 status` and PIPELINE_REPORT.md SHALL show how many calls needed a repair and the most frequent schema errors, read from the journal's `repairs` entries.

#### Scenario: The report names the costly validator
- **WHEN** four of six lens calls were repaired and all four reasons name `source`
- **THEN** the report's extraction section lists 4 repaired calls and `source` as the top reason
