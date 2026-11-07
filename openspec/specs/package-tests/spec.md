# package-tests Specification

## Purpose
Every change package ships a language-agnostic acceptance contract — one checklist
section per rule, with the machine-readable scenario file beside it — so "the rebuilt
behavior matches the rule" is checkable against something the package itself carries,
whatever test framework the implementing project chooses.

## Requirements

### Requirement: Acceptance checklists per change
`parity prepare` SHALL write `tests/acceptance.md` into every gate-passed change
directory: one section per rule — the rule's Given/When/Then, its edge cases, its
citation, and its closure rule ("closes on parity `same`/`meets`, or on a
disposition-backed `expected_diff`") — plus the machine-readable
`parity/scenarios.json` beside it, keyed to the same rule ids.

#### Scenario: A checklist section carries the whole rule
- **WHEN** a change with two rules prepares
- **THEN** its `tests/acceptance.md` holds two sections, each naming the rule id, its scenario, its citation, and the closure rule

### Requirement: Checklists are proposals, not contracts
Checklist files SHALL carry the generated banner, and implementers MAY replace the
checklist with framework-specific tests provided the rule ids and scenario keys survive
— the closure checks key off those, not the file contents — except in a handed-off
target, where a `legacy-port` change's `tests/acceptance.md` is its parity evidence and
SHALL be kept.

#### Scenario: A rewritten checklist still closes
- **WHEN** an implementer replaces a checklist with JUnit tests whose names carry the rule ids
- **THEN** parity recording and status still resolve those rules by id

#### Scenario: A target's evidence file is not replaceable
- **WHEN** the `tests/acceptance.md` of a `legacy-port` change in a handed-off target is deleted
- **THEN** `ds2 handoff check` reports `E_HANDOFF_KEY` for each of the change's requirements

### Requirement: The tracker sees parity coverage
The tracker SHALL join each run's parity store onto items through the citation join,
record verdicts on the items' extensible keys, and add a per-feature `parityDecided`
count (rules of the feature's items with recorded verdicts) to the rollups.

#### Scenario: A verified rule shows on its feature
- **WHEN** a feature's item carries a rule with a recorded `same` verdict
- **THEN** the item's record carries the verdict and the feature's rollup counts one decided
