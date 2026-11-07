# Spec Delta

## MODIFIED Requirements

### Requirement: The harness is exported write-once
Handoff SHALL export the run's parity harness and adapter files to `<target>/.derive-spec/parity/` at the same relative paths, writing each file that is absent in the target. When the target already holds a harness set, handoff SHALL replace it only when the target's harness and every adapter there is byte-identical to a template ds2 has shipped; otherwise it SHALL keep them all and warn `W_PARITY_HARNESS_KEPT` naming each edited file.

#### Scenario: A filled-in adapter survives
- **WHEN** the operator filled in `.derive-spec/parity/adapters/` files in the target and handoff runs again
- **THEN** those files are unchanged and are listed as kept, and handoff warns `W_PARITY_HARNESS_KEPT` naming them

#### Scenario: An unedited exported harness follows the run
- **WHEN** the target holds the harness and adapters exactly as an earlier handoff exported them, the run was since prepared with `--interface http`, and handoff runs again
- **THEN** the target's harness and stub adapters are byte-identical to the run's, and each is listed as written
