# Spec Delta

## ADDED Requirements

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
