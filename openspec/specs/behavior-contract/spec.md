# behavior-contract Specification

## Purpose
Show the approver, in the proposal package, which requirements must keep working exactly as specified (the package's P0 statements), and keep that list on statements a person has reviewed.

## Requirements

### Requirement: The proposal lists the Behavior Contract
When a package has P0 statements, the rendered `proposal.md` SHALL contain a `## Behavior Contract` section listing each P0 requirement by its title. Where a decision or a planned fix may change a listed requirement, its line SHALL carry a pointer to that decision or fix. The section SHALL come after What Changes and When Users Get It and before Capabilities, and SHALL NOT count toward the proposal's core-narrative length. A package with no P0 statement SHALL render no such section.

#### Scenario: Contract rendered
- **WHEN** `derive-spec render` writes a package with three P0 statements, one of them affected by decision 2
- **THEN** `proposal.md` has a `## Behavior Contract` section with three lines, and the affected line points to decision 2

#### Scenario: No critical statement
- **WHEN** a package has no P0 statement
- **THEN** `proposal.md` has no `## Behavior Contract` section and `proposal check` reports no contract finding

### Requirement: The contract rests on reviewed statements
`derive-spec proposal check` SHALL report:
- `P_CONTRACT_NEEDS_EDITS` as an error for each P0 statement whose review mark is `needs-edits`;
- `P_CONTRACT_UNREVIEWED` as a warning listing the P0 statements that have no review mark.

#### Scenario: Needs edits
- **WHEN** a P0 statement's review mark is `needs-edits`
- **THEN** `proposal check` exits 1 with `P_CONTRACT_NEEDS_EDITS` naming it

#### Scenario: Unreviewed
- **WHEN** two P0 statements have no review mark
- **THEN** `proposal check` warns `P_CONTRACT_UNREVIEWED` naming both, and the warning alone does not fail the check

### Requirement: The contract section matches the ledger
`derive-spec proposal check` SHALL report `P_CONTRACT_SECTION` as an error in either case:
- the package has P0 statements but `proposal.md` lacks the `## Behavior Contract` section;
- the section omits a P0 statement.

#### Scenario: Stale render
- **WHEN** a statement is set to P0 after the package was rendered
- **THEN** `proposal check` reports `P_CONTRACT_SECTION` until `derive-spec render` runs again

### Requirement: Priority coverage is checked
`derive-spec proposal check` SHALL warn:
- `P_PRIORITY_UNRATED`, with the count, when live statements of the package have no priority;
- `P_P0_SHARE` when the share of the package's live statements that are P0 exceeds `p0_share_max` from `derive-spec.yaml` (default 0.25, one in four).

A `p0_share_max` that is not a number greater than 0 and at most 1 SHALL make `proposal check` exit 2, naming the key.

#### Scenario: Unrated pilot package
- **WHEN** `proposal check` runs on a package whose statements were drafted before priority existed
- **THEN** it warns `P_PRIORITY_UNRATED` with the number of unrated statements, and fails on nothing new

#### Scenario: Too many critical
- **WHEN** 30 of a package's 100 live statements are P0 and `derive-spec.yaml` sets no `p0_share_max`
- **THEN** `proposal check` warns `P_P0_SHARE`

#### Scenario: A package that is mostly critical
- **WHEN** `derive-spec.yaml` sets `p0_share_max: 0.5` and 30 of 100 live statements are P0
- **THEN** `proposal check` reports no `P_P0_SHARE`

#### Scenario: Bad setting
- **WHEN** `derive-spec.yaml` sets `p0_share_max: 2`
- **THEN** `proposal check` exits 2 naming `p0_share_max`

### Requirement: The contract rests on undisputed statements
`derive-spec proposal check` SHALL report `P_CONTRACT_DISPUTED` as an error for each P0 statement where both of these hold:
- the statement is disputed: its referee verdict is `refuted` or `wrong-citation`, or either panel answer says `p0_justified: false` or `faithful: false`;
- no person has marked it `accepted` after the disputing answer was recorded.

#### Scenario: Refuted P0
- **WHEN** a P0 statement's referee verdict is `refuted`
- **THEN** `proposal check` exits 1 with `P_CONTRACT_DISPUTED` naming it

#### Scenario: Accepted after the dispute
- **WHEN** a person marks that statement `accepted` after the verdict was recorded
- **THEN** `proposal check` no longer reports `P_CONTRACT_DISPUTED` for it

#### Scenario: Accepted before the dispute
- **WHEN** a statement was accepted, and a later panel answer says `faithful: false`
- **THEN** `proposal check` reports `P_CONTRACT_DISPUTED` for it
