# Spec Delta

## ADDED Requirements

### Requirement: A deleted export's keys are refuted
A change that the run's handoff record lists as exported or adopted, but which is found neither under the target's `openspec/changes/` nor under its archive, SHALL be reported as removed, and each key of its run copy SHALL be classified `refuted`, unless another port change of the target carries that key.

#### Scenario: An exported change deleted from the target
- **WHEN** the operator runs `rm -rf openspec/changes/derive-alpha` in the target, and its only key is RULE-002
- **THEN** `ds2 handoff check <target> --json` lists `derive-alpha` as removed, classifies RULE-002 `refuted`, and counts one refuted key

#### Scenario: A deleted change whose key moved
- **WHEN** `derive-alpha` was deleted after its RULE-002 requirement and entry were moved into `derive-beta`
- **THEN** RULE-002 is not classified `refuted`
