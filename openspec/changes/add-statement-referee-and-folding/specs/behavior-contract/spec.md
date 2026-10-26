# Spec Delta

## ADDED Requirements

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
