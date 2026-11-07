# Spec Delta

## MODIFIED Requirements

### Requirement: The harness is exported write-once
Handoff SHALL export the run's parity harness and adapter files to `<target>/.derive-spec/parity/` at the same relative paths, writing each file that is absent in the target. When the target already holds a harness set, handoff SHALL replace it with the current templates for the target's interface (its own declaration, else the run's) only when the harness and every adapter there is byte-identical to a template ds2 has shipped; otherwise it SHALL keep them all, and SHALL warn `W_PARITY_HARNESS_KEPT` naming each edited file unless the harness is already that template.

#### Scenario: A filled-in adapter survives
- **WHEN** the operator filled in `.derive-spec/parity/adapters/` files in a target whose harness an earlier ds2 shipped, and handoff runs again
- **THEN** those files are unchanged and are listed as kept, and handoff warns `W_PARITY_HARNESS_KEPT` naming them

#### Scenario: Filled adapters under the current harness raise no warning
- **WHEN** the target's harness is the current template for its interface, the operator filled in its adapters, and handoff runs again
- **THEN** those files are unchanged and are listed as kept, and handoff reports no `W_PARITY_HARNESS_KEPT`

#### Scenario: An unedited exported harness follows the run
- **WHEN** the target holds the harness and adapters exactly as an earlier handoff exported them, the run was since prepared with `--interface http`, and handoff runs again
- **THEN** the target's harness and stub adapters are byte-identical to the run's, and each is listed as written
