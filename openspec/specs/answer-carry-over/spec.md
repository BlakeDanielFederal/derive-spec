# answer-carry-over Specification

## Purpose
Lets a person's earlier decisions reach a new run of the same legacy code: a prior run's
answered rules and target judgments are matched to the new run's rules by citation, offered
back in the new run's packet for confirmation, and never applied without it.

## Requirements

### Requirement: Carry requires the same source
`ds2 packet build <run-B> --carry-from <run-A>` SHALL refuse, writing nothing and exiting 2, with `E_CARRY_SOURCE_CHANGED` naming both fingerprints when the two runs' recorded source fingerprints differ, and with `E_EXTRACT_PARTIAL` when either run's catalog is a mid-run checkpoint.

#### Scenario: Changed code is refused
- **WHEN** run A's state records source fingerprint `85b0…` and run B's records `c41e…`
- **THEN** `ds2 packet build <run-B> --carry-from <run-A>` exits 2 with `E_CARRY_SOURCE_CHANGED` naming both, and no packet or `.derive-spec/carry.json` is written

#### Scenario: A slice of the same code may carry
- **WHEN** run B extracted the same legacy tree as run A with `--pattern 'conduit/articles/*'`
- **THEN** the fingerprints match and the carry proceeds

### Requirement: Rules match by citation overlap
A run A rule and a run B rule SHALL match when they cite the same file and their line ranges overlap by at least half of the lines the two ranges span together, comparing each rule's citation and its other recorded sightings and taking the best pair. Rule ids, names, and wording SHALL NOT decide a match.

#### Scenario: A renamed rule at the same lines matches
- **WHEN** run A's RULE-012 "Article slug auto-derived from title on creation" cites `conduit/articles/models.py:72-74` and run B's RULE-003 "Slug derived from title" cites the same range
- **THEN** RULE-012 matches RULE-003

#### Scenario: Distant lines in one file do not match
- **WHEN** run A's rule cites `conduit/articles/views.py:20-25` and run B's rule cites `conduit/articles/views.py:70-75`
- **THEN** the two rules do not match

### Requirement: A split answer reaches every matching rule
A run A answer whose rule matches several run B rules SHALL be carried to each of them.

#### Scenario: One answer, two new rules
- **WHEN** run A's RULE-017 `change` answer cites `views.py:61-67` and run B's RULE-015 and RULE-017 both cite `views.py:61-67`
- **THEN** both B rules' packet items carry run A's RULE-017 answer

### Requirement: Agreeing answers are pre-filled
A carried packet item SHALL tick the box of its matching run A answers when they all record the same disposition, and SHALL put run A's note in its notes region when exactly one distinct note was recorded; when the answers disagree, no box SHALL be ticked and every carried answer SHALL be shown.

#### Scenario: One carried change is pre-filled
- **WHEN** run B's RULE-031 matches only run A's RULE-026, answered `change` with note "return 404 for a missing article"
- **THEN** RULE-031's packet item has `change` ticked and that note between its notes markers

#### Scenario: Conflicting answers stay open
- **WHEN** run B's RULE-031 matches run A's RULE-026 (`change`) and RULE-027 (`keep`)
- **THEN** RULE-031's packet item has no box ticked and lists both answers with their notes

### Requirement: Carried items show both readings
Each carried packet item SHALL name every matching run A rule with its name, its Given/When/Then reading, its recorded answer, and the run it came from, beside run B's own rule card.

#### Scenario: Contradicting readings are visible
- **WHEN** run A's RULE-026 reads "author-gated, no existence check" and run B's RULE-031 reads "no existence or ownership guard" at `conduit/articles/views.py:70-75`
- **THEN** RULE-031's packet item shows both readings, labeled by run

### Requirement: Nothing takes effect before ingest
Carrying SHALL NOT write run B's dispositions store; a carried answer SHALL be recorded only when the packet holding it is ingested, and until then the rule SHALL stay keep-by-default.

#### Scenario: An uningested carry changes nothing
- **WHEN** `ds2 packet build <run-B> --carry-from <run-A>` runs and the packet is not ingested
- **THEN** run B's `.derive-spec/dispositions.json` is unchanged and `ds2 propose <run-B>` drafts every rule as `keep`

### Requirement: Ingested carried answers record their origin
When ingest records an answer for a run B rule listed in the recorded match table, the stored entry SHALL name run A's run id and the run A keys it was carried from, taken from the match table and not from packet text.

#### Scenario: A confirmed answer keeps its lineage
- **WHEN** the packet with RULE-031 pre-filled from run A's RULE-026 is ingested with `change` still ticked
- **THEN** run B's store gains a `change` entry for RULE-031 whose `carriedFrom` names run A's id and RULE-026

### Requirement: The match table is recorded
A carry SHALL write run B's `.derive-spec/carry.json` with the source run's path, run id, and fingerprint, the overlap threshold used, and, per matched run B rule, its run A keys with their overlap, reading, answer, and judgment, plus every unmatched run A answer. A later `packet build` without `--carry-from` SHALL reuse it; a new `--carry-from` SHALL replace it.

#### Scenario: A rebuild keeps the carry
- **WHEN** `ds2 packet build <run-B> --carry-from <run-A>` ran once and `ds2 packet build <run-B>` runs again
- **THEN** the rebuilt packet holds the same carried items

### Requirement: Unmatched answers are reported
Every run A answer whose rule matches no run B rule SHALL be reported `W_CARRY_UNMATCHED` naming the run A key and its answer, and naming the nearest run B rule when one overlaps at all.

#### Scenario: A decision without a home is visible
- **WHEN** run A's RULE-040 was answered `skip` and no run B rule cites its file
- **THEN** the packet build reports `W_CARRY_UNMATCHED` naming RULE-040 and `skip`

### Requirement: Prior target judgments are flagged
For a handed-off run A, a run B packet item SHALL flag each matching run A key that run A's target classifies `refuted`, `correction`, or `evidence-only`, and SHALL flag a run A hand-added key whose citation matches the run B rule; no judgment SHALL be recorded as an answer. A derived key that the operator moved from one port change to another SHALL be judged by the change that holds it now: it SHALL NOT be flagged as refuted or as added by hand.

#### Scenario: A refutation travels as a flag
- **WHEN** run A's operator refuted RULE-033 in the target and run B's RULE-029 cites the same lines
- **THEN** RULE-029's packet item says run A's operator refuted the rule at those lines, and no box is ticked for it

#### Scenario: A hand-added rule is found again
- **WHEN** run A's target holds hand key `derive-article-favorites/h1` citing `models.py:103-110` and run B's RULE-044 cites `models.py:104-110`
- **THEN** RULE-044's packet item says run B found what run A's operator added by hand

#### Scenario: A rule moved between port changes
- **WHEN** run A's operator moved RULE-001's requirement and entry from `derive-setup` to `derive-alpha`, unedited, and run B's RULE-002 cites the same lines
- **THEN** RULE-002's packet item carries no refuted flag and no added-by-hand flag

### Requirement: An unreadable prior target is a warning
When run A has a handoff record but its target cannot be read, the carry SHALL warn `W_CARRY_TARGET_UNREAD` and SHALL still carry run A's answers.

#### Scenario: A moved target does not block the answers
- **WHEN** run A's handoff target was deleted
- **THEN** the packet build warns `W_CARRY_TARGET_UNREAD` and run A's answers are still carried

### Requirement: A carry after propose names the drafts to redo
When run B's changes have already been drafted, `packet build --carry-from` and the ingest of carried answers SHALL warn `W_CARRY_AFTER_PROPOSE` naming each group whose rules carry answers and its re-draft command `ds2 propose <run-B> --only <slug> --redraft`, or stating that the group's change is frozen when run B was handed off; no draft SHALL be rewritten by the carry or the ingest.

#### Scenario: Drafts that predate the answers are named
- **WHEN** run B's propose stage is done and a carry pre-fills answers for rules in group `article-comments`
- **THEN** the packet build warns `W_CARRY_AFTER_PROPOSE` naming `article-comments` and `ds2 propose <run-B> --only article-comments --redraft`, and run B's change files keep their sha256

### Requirement: Verdicts are not carried
A carry SHALL NOT copy any parity verdict into run B.

#### Scenario: A's verdicts stay with A
- **WHEN** run A's parity store holds 56 verdicts and a carry runs
- **THEN** run B's `.derive-spec/parity.json` is unchanged

### Requirement: Carry reads only
A carry SHALL make no runner call and SHALL leave every file of run A and of its target byte-identical.

#### Scenario: Run A is untouched
- **WHEN** a carry from run A completes
- **THEN** every file under run A and its target has the sha256 it had before
