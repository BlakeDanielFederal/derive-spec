# Spec Delta

## Purpose

Every proposal package ships with spec-aligned unit-test skeletons in the target framework's
own idiom, so "implementation makes the tests pass" is a property of the package shape instead
of a habit of the implementer.

## ADDED Requirements

### Requirement: Render writes test skeletons per package
`render` SHALL write a `tests/` directory into each proposal package: one file per statement
group, keyed to statement ids and their scenarios, written in the framework idiom the tasks
generator already knows — driven by that generator's idiom table, so a new target framework is
a data addition, not code.

#### Scenario: A Spring target gets Spring tests
- **WHEN** a package of three statement groups renders for a Spring Boot target
- **THEN** `tests/` holds three files keyed by statement ids, each naming its scenarios and written in the generator's MockMvc/H2 idiom

#### Scenario: A scenario-less statement still gets its file
- **WHEN** a package's statement group carries statements whose scenarios exist but no parity run has happened
- **THEN** its test file still exists and fails open — it asserts the scenarios and is made to pass by implementation

### Requirement: Skeletons are proposals, not contracts
Test skeletons SHALL carry the do-not-edit provenance banner of generated files, and
implementers MAY rewrite them freely, provided statement keys and scenario names survive the
rewrite — the closure checks key off those, not the file contents.

#### Scenario: A rewritten file still closes obligations
- **WHEN** an implementer rewrites a generated test file in a different structure but keeps the statement ids and scenario names
- **THEN** obligation closure on the executed-test path still resolves and reports the same results