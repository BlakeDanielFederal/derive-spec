# Spec Delta

## ADDED Requirements

### Requirement: A reference is provided before it is used
ds2 SHALL reject a drafted act in which a `{{name}}` in a step's path, headers or body is neither a parameter the act declares nor a value captured by an earlier step. The rule SHALL be reported `W_ACT_REJECTED` with the step and the name, and the other acts of the same reply SHALL be kept.

#### Scenario: A token nobody captured
- **WHEN** an act's second step sends `Authorization: Token {{tok}}` and its first step captures nothing
- **THEN** the act is not stored and the command reports `W_ACT_REJECTED` naming the step and `tok`

#### Scenario: A capture used before it exists
- **WHEN** step `a` uses `{{token}}` and step `b`, which comes after it, captures `token`
- **THEN** the act is rejected naming step `a` and `token`

#### Scenario: A parameter is always available
- **WHEN** a step uses `{{title}}` and the act declares the parameter `title`
- **THEN** the act is stored

### Requirement: Expected values are literal
ds2 SHALL reject a drafted act whose expected values, in the act or in any of its cases and at any depth, contain `{{`, reporting `W_ACT_REJECTED` with the expectation's location.

#### Scenario: An expectation that echoes a parameter
- **WHEN** an act expects `cors_login.headers.access-control-allow-origin` to equal `{{origin}}`
- **THEN** the act is not stored and the command reports `W_ACT_REJECTED` naming that location

### Requirement: Stored acts follow the current checks
Because `analysis/acts.json` is rebuilt from the journaled replies on every `ds2 acts draft`, a run drafted before a check existed SHALL have that check applied by its next `ds2 acts draft`, with no runner call spent on the acts.

#### Scenario: An older run is re-checked for free
- **WHEN** a run's stored acts include one using an uncaptured name, and `ds2 acts draft <run>` runs again
- **THEN** that act is removed with `W_ACT_REJECTED`, the other acts keep their entries, and no act-drafting call is spent
