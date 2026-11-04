# statement-folding Specification

## Purpose

Fold statements that describe the same behavior into one, so that shared behavior drafted from several entry points is specified once. The CLI finds candidates from overlapping evidence, the agent decides each fold the way it decides retirements today, and nothing the folded statements raised is lost.

## Requirements

### Requirement: Fold candidates come from overlapping evidence
`derive-spec fold candidates` SHALL list groups of two or more live statements. Two statements SHALL be linked when the cited lines they share cover at least half of the cited lines of the smaller of the two. Groups SHALL be formed from these links, transitively. The command SHALL look across feature packages, SHALL ignore properties files, and SHALL skip pairs recorded as kept separate. Each group SHALL list, for every member, its id, package, title, requirement and the overlapping ranges. `--module M` or `--module M/FP` SHALL keep only the groups with a member in that module or package.

#### Scenario: Shared check drafted twice
- **WHEN** two statements from different bundles both cite lines 61–62 of the same file
- **THEN** `fold candidates` lists them as one group with that overlap

#### Scenario: Shared helper only
- **WHEN** two statements of 30 cited lines each share 3 lines of a helper they both call
- **THEN** `fold candidates` does not link them

#### Scenario: Kept separate earlier
- **WHEN** that pair was submitted earlier as `keep_separate`
- **THEN** `fold candidates` no longer lists it

### Requirement: The agent submits folds and keep-separate answers
`derive-spec fold --stdin` SHALL accept a submission `{"folds": [{"keep", "fold", "reason"}], "keep_separate": [{"ids", "reason"}]}` validated against the packaged fold-submission schema. A reason is required for every item. The command SHALL refuse a fold, giving the finding, in any of these cases:
- an id is not a live statement (`E_FOLD_UNKNOWN`);
- the kept statement is also in its fold list, or a statement appears in two folds (`E_FOLD_CONFLICT`);
- a folded statement shares no overlapping cited range with the kept one (`E_FOLD_NO_OVERLAP`).

`--dry-run` SHALL run every check and write nothing. A refused item SHALL make the command exit 1 without applying the other items.

#### Scenario: Unrelated statements
- **WHEN** a fold names two statements whose evidence never overlaps
- **THEN** `fold` refuses it with `E_FOLD_NO_OVERLAP` and nothing changes

#### Scenario: Dry run
- **WHEN** a valid fold is submitted with `--dry-run`
- **THEN** the result lists what would be folded and the ledger and statement files are unchanged

### Requirement: Applying a fold keeps everything traceable
For each folded statement, applying a fold SHALL:
- retire it, with a history entry naming the fold and its reason;
- record `folded_into` with the kept id;
- keep its entry and versions in the ledger.

The kept statement's ledger entry SHALL record each folded statement's id, title, requirement, gaps, suspected defect and reason. The kept statement's text, judge verdict, referee verdict and review mark SHALL NOT change.

#### Scenario: Fold applied
- **WHEN** CASE-061 is folded into CASE-012 with a reason
- **THEN** CASE-061 is retired with `folded_into: CASE-012`, and CASE-012's entry records CASE-061's title, requirement, gaps and suspected defect

### Requirement: Folded questions stay before the plan
The gaps and suspected defects of statements folded into a kept statement SHALL count as that kept statement's open questions for `E_PLAN_GAPS`. `proposal facts` SHALL list them on the kept statement, and SHALL list each folded statement among the dropped statements with "folded into <id>" as its reason.

#### Scenario: Folded gap unanswered
- **WHEN** a folded statement had a gap and the kept statement is referenced by no plan item
- **THEN** `proposal submit` reports `E_PLAN_GAPS` for the kept statement

### Requirement: Keep-separate answers are remembered
A `keep_separate` item SHALL be recorded on both statements' ledger entries with its reason, and SHALL change nothing else.

#### Scenario: Recorded both ways
- **WHEN** `keep_separate` names CASE-012 and CASE-061
- **THEN** both entries record the other id with the reason, and neither statement changes otherwise

### Requirement: The review skill teaches conservative folding
The `derive-spec-review` skill SHALL instruct the agent as follows:
- run `fold candidates`, and fold only statements that would be implemented and tested as one thing (same inputs, outputs, conditions and side effects);
- keep the clearest statement;
- answer every other candidate pair with `keep_separate`;
- always submit with `--dry-run` first.

#### Scenario: Installed skill
- **WHEN** `derive-spec init` installs the review skill
- **THEN** it states the fold rule, the keep-separate answer and the dry-run-first step