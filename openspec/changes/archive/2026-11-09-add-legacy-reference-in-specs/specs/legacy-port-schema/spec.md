# Spec Delta

## ADDED Requirements

### Requirement: The specs instruction defines the legacy line

The schema's specs template SHALL show a `**Legacy**:` line between a requirement's description and its first scenario, and its specs instruction SHALL state the line's shape (one per key: key, backticked citation, optional anchor, optional other ranges), that it repeats the key's acceptance entry ranges, that it is evidence and not requirement text, and that correcting a citation updates the line with the entry. The anchor SHALL be allowed on that line only.

#### Scenario: The instruction and template carry the line

- **WHEN** `openspec instructions specs --change <change> --json` runs in a handed-off target
- **THEN** its template holds a `**Legacy**:` line after the requirement text and before `#### Scenario:`, and its instruction states the mirror rule, that the line is not requirement text, and that the legacy anchor may appear on it while internal names stay out of requirement text

#### Scenario: A hand-written change with the line validates

- **WHEN** a hand-written port change's requirement holds a `**Legacy**:` line and a 480-character description
- **THEN** `openspec schema validate legacy-port` and `openspec validate <change> --strict` both pass in the target
