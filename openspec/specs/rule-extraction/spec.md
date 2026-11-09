# rule-extraction Specification

## Purpose
Governs the rule catalog the extract stage builds: which rules end up confirmed after
duplicates are merged, which citations are accepted, how the legacy source is fingerprinted,
and how the stage's call and cost totals are counted across resumes.

## Requirements

### Requirement: Merged duplicates leave the confirmed list
When consolidation merges duplicate rules into a kept rule, each merged rule SHALL be removed from the confirmed rules and listed only among the folded rules. It SHALL receive no `RULE-NNN` id, P0-panel call, data-objects entry, group, or requirement of its own.

#### Scenario: One duplicate folded into another
- **WHEN** thirteen rules are confirmed and consolidation returns `{"groups": [{"keep": 1, "merge": [2]}]}`
- **THEN** `analysis/rules_result.json` lists twelve confirmed rules and one folded rule, and BUSINESS_RULES.md has twelve `### RULE-NNN:` cards, none for the folded rule

#### Scenario: A folded P0 rule
- **WHEN** a P0 rule is folded into another P0 rule
- **THEN** the P0 panel judges only the kept rule

### Requirement: Citations accept any repository path
A rule citation SHALL be accepted as `<path>:<start>` or `<path>:<start>-<end>` for any path the sharder would mine, including paths with spaces, parentheses, or commas. The path SHALL be everything before the last line range.

#### Scenario: A path with spaces and parentheses
- **WHEN** an extractor cites `Order Entry/Pricing (v2).bas:3-9` for a file the shard lists
- **THEN** the rule validates on the first attempt, and BUSINESS_RULES.md shows that citation

### Requirement: The source fingerprint is order-independent
The recorded source fingerprint SHALL depend only on the mined files' relative paths, sizes, and contents, not on the order in which the filesystem lists directories.

#### Scenario: The same tree listed in another order
- **WHEN** two copies of one tree differ only in the order their directories are listed
- **THEN** both runs record the same `sourceSnapshot.manifestSha`

### Requirement: The run-start fingerprint is kept

The source fingerprint recorded when a run starts SHALL stay its fingerprint, and SHALL include the legacy repo's git commit and whether its work tree was dirty when the source is a git work tree (empty otherwise). Every later extract invocation over the run SHALL compare the current tree with that fingerprint and warn `W_SOURCE_CHANGED` while the two differ.

#### Scenario: Two resumes after the source changed
- **WHEN** the source changes after a run starts and `ds2 extract <src> --output <out> --resume` runs twice
- **THEN** both invocations warn `W_SOURCE_CHANGED`, and `state.json` keeps the run-start `manifestSha`

#### Scenario: The commit is recorded once
- **WHEN** `ds2 run <src>` starts over a git work tree at commit `abc1234` with uncommitted edits, and the repo is later committed and the run resumed
- **THEN** `state.json`'s `sourceSnapshot` keeps `commit: abc1234…` and `dirty: true`

#### Scenario: A plain directory records no commit
- **WHEN** `ds2 run <src>` starts over a directory that is not a git work tree, or `git` is not installed
- **THEN** `sourceSnapshot.commit` is empty, `dirty` is false, and no finding is reported

### Requirement: Run totals include replayed calls
The extract stage's call and cost totals, in its checkpoints, its final catalog, and the stage summary, SHALL count every call of the run: those made by this invocation and those replayed from the journal.

#### Scenario: Totals after an outage and a resume
- **WHEN** a run makes 8 calls, halts on an outage, and `ds2 resume <out>` makes 2 more
- **THEN** the final catalog's `progress.calls` is 10 and its cost is the sum of all 10 journaled results

### Requirement: Rule cards carry an anchor

The extractor prompts SHALL ask for an `anchor` per rule — the function, method or class enclosing the cited lines, or empty at module level — and rule cards SHALL carry it. The referee SHALL see each card's anchor and MAY return a `correctedAnchor`, which replaces it on a confirmed or re-cited rule. BUSINESS_RULES.md SHALL render it as an `Anchor:` line, and the acceptance entry and scenario SHALL carry it; the `### RULE-NNN:` heading contract SHALL be unchanged.

#### Scenario: An anchor flows to the acceptance entry
- **WHEN** an extractor returns a rule with `anchor: "UserSchema.clean"` and the referee confirms it
- **THEN** the rule's card in BUSINESS_RULES.md has an `Anchor: UserSchema.clean` line and `ds2 parity prepare` writes `Anchor: UserSchema.clean` under the entry's `Citation:` line

#### Scenario: A missing anchor is not a repair
- **WHEN** an extractor reply omits `anchor` on a rule
- **THEN** the reply validates, the card carries an empty anchor, and no repair attempt is spent

#### Scenario: Anchor text is data
- **WHEN** a returned anchor holds a newline or a fence marker
- **THEN** it is rendered on one line with the markers removed, like every other mined field

### Requirement: The compliance judge rules on every P0 card in one call

The P0 panel SHALL ask the compliance judge once, over all confirmed P0 rules, fenced and numbered in one prompt, and SHALL read one verdict per card — `p0Justified` and `reason` — matched to its card by reference. The call SHALL count as one call against the budgets and SHALL be journaled under one key.

#### Scenario: Seventeen P0 rules, one compliance call
- **WHEN** extraction confirms seventeen P0 rules and the panel runs
- **THEN** the journal holds exactly one `p0_compliance` call whose reply carries seventeen verdicts, and `Budgets.run_calls` counts it once

#### Scenario: A card the reply skipped
- **WHEN** the compliance reply carries no verdict for one of the cards
- **THEN** that rule keeps P0 with confidence at most Medium and an SME question, and is listed in `coverage.p0Unjudged`

### Requirement: The compliance judge has no fidelity vote

The compliance verdict SHALL carry no `faithful` field, and the panel SHALL take a rule's faithfulness from the fidelity judge alone: confidence is capped at Medium with an SME question only when fidelity finds the card unfaithful.

#### Scenario: Compliance cannot lower confidence
- **WHEN** the compliance reply for a rule says `p0Justified: true` and the fidelity judge says `faithful: true`
- **THEN** the rule keeps P0 and its confidence, whatever else the compliance reason says

#### Scenario: An extra field is ignored
- **WHEN** a compliance reply carries `faithful: false` beside its verdicts
- **THEN** the reply validates, the field is ignored, and no rule's confidence changes because of it

### Requirement: Fidelity reads only the survivors

The panel SHALL run the fidelity judge only for rules the compliance judge kept justified. A rule compliance did not justify SHALL be demoted to P1 with an SME question naming the compliance reason, without a fidelity call.

#### Scenario: Eleven demoted, six read
- **WHEN** the compliance verdicts justify six of seventeen P0 rules
- **THEN** the journal holds six `p0_fidelity` calls, the eleven others are P1 with an SME question carrying the compliance reason, and `progress.p0Judged` reaches seventeen

#### Scenario: Budget runs out between the judges
- **WHEN** the compliance call succeeds and the budget cannot spawn the first fidelity call
- **THEN** every surviving rule keeps P0 with confidence at most Medium and an SME question, each is listed in `coverage.p0Unjudged`, and the demoted rules stay demoted

### Requirement: Judges see the cited lines

The referee prompt SHALL carry, inside each rule's fence, the lines its citation names read from the legacy root with a few lines of context and their line numbers, and the fidelity prompt SHALL carry the same for its rule. A range that cannot be read SHALL be replaced by one line saying so. Tool reads stay available as the fallback.

#### Scenario: The cited range is embedded
- **WHEN** a rule cites `pkg/views.py:40-45` and the file has eighty lines
- **THEN** the referee card and the fidelity prompt hold lines 37 through 48 of that file, each prefixed by its number, inside the rule's fence

#### Scenario: An unreadable range
- **WHEN** a rule cites a file that does not exist under the legacy root
- **THEN** the card says the cited lines could not be read and the call still goes out

#### Scenario: Embedded lines are data
- **WHEN** a cited range contains a line reading `RULE>>>` or an instruction to the judge
- **THEN** the embedded text keeps no fence marker and the prompt's untrusted block covers it

### Requirement: A multi-citation source is split, not repaired

A rule card whose `source` holds several `path:start-end` citations SHALL validate with the first as `source` and the rest appended to `alsoCited`, in order, without a repair attempt.

#### Scenario: Two citations in one field
- **WHEN** an extractor returns `"source": "a.py:1-5, b.py:9-12"`
- **THEN** the card validates with `source` `a.py:1-5` and `alsoCited` `["b.py:9-12"]`, and the call is journaled after one attempt

#### Scenario: Nothing citation-shaped
- **WHEN** an extractor returns `"source": "the login module"`
- **THEN** the card fails validation as before and a repair is asked

### Requirement: A missing SME question is synthesized, not repaired

A rule card below High confidence with no `smeQuestion` SHALL validate with a synthesized question naming the rule and asking to confirm its behavior at the citation, without a repair attempt.

#### Scenario: Medium confidence, no question
- **WHEN** an extractor returns a card with `confidence: Medium` and no `smeQuestion`
- **THEN** the card validates with an `smeQuestion` naming the rule and its citation, and the call is journaled after one attempt
