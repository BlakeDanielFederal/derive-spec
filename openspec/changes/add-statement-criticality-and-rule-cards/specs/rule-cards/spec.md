# Spec Delta

## Purpose

Give each statement a place for what makes a business rule usable beyond its one-sentence requirement. That means a worked example, the values and tables the rule uses, its edge cases and a suspected defect. The SpecStatements schema stays unchanged, and the extra text is still grounded where it states facts about the code.

## ADDED Requirements

### Requirement: Drafts may carry a rule card
A draft SHALL accept these optional fields, which together are the statement's rule card:
- `example`: an object with `given`, `when` and `then` strings;
- `parameters`: a list of `name` and `value` pairs;
- `edge_cases`: a list of strings;
- `suspected_defect`: a string.

Submit SHALL store the card on the statement's ledger entry and SHALL NOT write it into the SpecStatements document.

#### Scenario: Card stored
- **WHEN** a draft with an example, two parameters, one edge case and a suspected defect is accepted
- **THEN** the ledger entry holds that card and the package's statements file holds none of those fields

#### Scenario: No card
- **WHEN** a draft carries none of the card fields
- **THEN** submit accepts it as today, with no card-related finding

### Requirement: Card facts are grounded
Quoted strings and numbers in `parameters`, `edge_cases` and `suspected_defect` SHALL meet the same grounding as the requirement and its scenarios. A literal that appears neither in the cited lines nor in a constant or property the citation names SHALL reject the draft with `E_LITERAL_UNGROUNDED`, naming the card field. `example` values are illustrative and SHALL NOT be checked.

#### Scenario: Invented threshold
- **WHEN** a draft's parameters say the limit is 500 and no cited line or named constant holds 500
- **THEN** submit rejects it with `E_LITERAL_UNGROUNDED` naming `parameters`

#### Scenario: Illustrative example
- **WHEN** a draft's example uses the case number "P-26-0101", which appears nowhere in the code
- **THEN** that value raises no finding

### Requirement: A revision replaces the card
A revision SHALL replace the card with the revising draft's card, or with no card when the draft carries none. The replaced card SHALL be kept in the entry's versions.

#### Scenario: Card kept in versions
- **WHEN** a statement with a card is revised by a draft with a different example
- **THEN** the entry holds the new card, and its newest version records the old one

### Requirement: Suspected defects must be answered by the plan
A statement's current `suspected_defect`, and any suspected defect an earlier version carried, SHALL count as an open question for `E_PLAN_GAPS`. The proposal plan therefore SHALL address it with a decision, a planned fix, a deferred question or an out-of-scope item. In `review list`, a statement with a current suspected defect SHALL be listed at rank 0 with the reason "suspected defect".

#### Scenario: Unanswered defect
- **WHEN** a statement's card has a suspected defect and no plan item lists the statement
- **THEN** `proposal submit` and `proposal check` report `E_PLAN_GAPS` for it

#### Scenario: Defect dropped by a revision
- **WHEN** a revision removes a statement's suspected defect and no plan item lists the statement
- **THEN** `E_PLAN_GAPS` still reports it, because the earlier version's defect was never answered

#### Scenario: Review queue
- **WHEN** a statement judged supported has a suspected defect
- **THEN** `review list` places it at rank 0 with priority high and reason "suspected defect"

### Requirement: Cards reach drafters, plan writers and developers
The card and the statement's criticality SHALL appear in four places:
- the bundle's `existing_statements` digest, so a reviser can carry them over;
- `proposal facts`;
- the traceability sidecar;
- a `## Rule Details` section of the rendered `design.md`.

In `## Rule Details`, each statement with a card gets an entry under its requirement title. The entry shows the example marked as illustrative, the parameters as a table and the edge cases as a list; a suspected defect appears in the plan's own answer to it. The rendered `spec.md` SHALL NOT change.

#### Scenario: Design section
- **WHEN** `derive-spec render` writes a package in which two statements have cards
- **THEN** `design.md` has a `## Rule Details` section with an entry for each of the two, and `spec.md` is byte-identical to the render without cards

#### Scenario: Reviser sees the card
- **WHEN** a bundle is built for an entry point whose existing statements include one with a card
- **THEN** that statement's digest entry carries its criticality and card

### Requirement: The draft skill teaches one statement per business decision
The `derive-spec-draft` skill installed by `derive-spec init` SHALL instruct drafters as follows:
- write one statement per business decision or calculation, carrying its outcomes and side effects as scenarios;
- split only when another feature owns an effect or the effect is decided independently;
- put branch variants in `edge_cases` and value tables in `parameters`;
- record a probable defect in `suspected_defect`;
- give each statement a criticality, rating as `P0` only the few rules whose failure would defeat the system's purpose or be costly or irreversible.

The drafter agents for Claude Code, Copilot CLI and Codex SHALL carry the same rules.

#### Scenario: Installed skill
- **WHEN** `derive-spec init --tools claude,copilot,codex` installs into a scratch workspace
- **THEN** each installed draft skill and drafter agent states the granularity rule, the card fields and the criticality scale, and the draft skill's version is 1.5
