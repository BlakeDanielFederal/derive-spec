# Spec Delta

## MODIFIED Requirements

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
