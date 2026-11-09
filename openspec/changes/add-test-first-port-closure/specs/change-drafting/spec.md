# Spec Delta

## ADDED Requirements

### Requirement: Drafted tasks are test-first per key
The tasks drafting prompt and ds2's `tasks` rules SHALL require, for every rule key of the change, a task group that first writes the failing tests named in `tests/test-plan.md` for that key's scenarios, then implements, then records each row `green` with its proof command and runs the parity harness for the change. A drafted `tasks.md` SHALL name `tests/test-plan.md`.

#### Scenario: A drafted change orders tests before code
- **WHEN** `ds2 propose` drafts `tasks.md` for a change holding RULE-032 and RULE-033
- **THEN** each rule's task group opens with a task writing its ledger rows' tests red, followed by an implementation task, followed by a task recording `green` with a proof command, and the file names `tests/test-plan.md`

#### Scenario: Existing drafts are not re-spent
- **WHEN** a run whose propose stage is done is resumed after this change
- **THEN** no drafting call is made and its `tasks.md` files keep their sha256

### Requirement: Acceptance entries and ledger rows share their anchor
Where a drafting prompt's rule card carries an anchor, the card block SHALL show it as `anchor: <text>` after the citation, fenced like the rest of the card.

#### Scenario: The anchor reaches the drafter
- **WHEN** a rule with anchor `update_user` is drafted
- **THEN** the specs, design and tasks prompts' `RULE` fence for it holds `anchor: update_user` on the line after `citation:`
