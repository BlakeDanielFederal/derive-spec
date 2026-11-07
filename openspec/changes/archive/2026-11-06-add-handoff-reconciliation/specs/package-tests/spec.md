# Spec Delta

## MODIFIED Requirements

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
