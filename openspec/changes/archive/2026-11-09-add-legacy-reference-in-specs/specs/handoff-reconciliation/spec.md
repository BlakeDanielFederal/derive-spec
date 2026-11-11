# Spec Delta

## ADDED Requirements

### Requirement: Legacy lines are read outside the compared text

The requirement reader SHALL read every `**Legacy**:` line of a requirement block that is outside a fence onto that requirement, as its key, its cited ranges and its anchor, and SHALL leave the line out of the requirement's compared text and its scenario list. Adding, editing, or removing only legacy lines SHALL NOT change any key's classification.

#### Scenario: Adding lines to a handed-off spec

- **WHEN** the operator adds a `**Legacy**:` line under every requirement of an exported change whose run copy has none, and changes nothing else
- **THEN** `ds2 handoff check` classifies every key of that change `untouched` with tier `verified`

#### Scenario: Editing only a line

- **WHEN** the operator changes the range on RULE-012's `**Legacy**:` line and leaves its requirement text and acceptance entry unchanged
- **THEN** RULE-012 is classified `untouched`

#### Scenario: Ledger rows ignore the line

- **WHEN** `ds2 parity prepare <target>` regenerates `tests/test-plan.md` for a change whose requirements gained legacy lines
- **THEN** the ledger holds the same rows as before, one per key per `#### Scenario:`

### Requirement: Legacy lines agree with their evidence

`ds2 handoff check` SHALL report `W_SPEC_CITATION_DRIFT`, naming the change, the key, and both sets of ranges, when a requirement's legacy line names ranges other than its key's acceptance `Citation:` and `Also cited:` ranges, or names no key or a key the requirement does not end with. Ranges SHALL compare as sets of `path:start-end`, ignoring order, repeats, and the anchor. A requirement without a legacy line SHALL NOT be a finding.

#### Scenario: Fixed evidence leaves the spec's line behind

- **WHEN** the operator changes RULE-012's acceptance `Citation:` to `conduit/user/views.py:57-66` and its `**Legacy**:` line still names `conduit/user/views.py:63-64`
- **THEN** `ds2 handoff check` reports `W_SPEC_CITATION_DRIFT` naming the change, RULE-012, and both ranges, reports no `W_HANDOFF_SPEC_STALE` for RULE-012, and exits 1

#### Scenario: A line under the wrong requirement

- **WHEN** a requirement ending `(RULE-012)` holds a `**Legacy**: RULE-099` line
- **THEN** `ds2 handoff check` reports `W_SPEC_CITATION_DRIFT` naming the change and RULE-099

#### Scenario: Specs without lines stay quiet

- **WHEN** a target change, exported before this change or written by hand, has no `**Legacy**:` line in any requirement
- **THEN** `ds2 handoff check` reports no `W_SPEC_CITATION_DRIFT` for it

#### Scenario: An anchor difference is not drift

- **WHEN** a legacy line names the same ranges as its acceptance entry but a different anchor
- **THEN** `ds2 handoff check` reports no `W_SPEC_CITATION_DRIFT` for that key

## MODIFIED Requirements

### Requirement: Edits are classified by which file changed

A key's requirement side SHALL be every requirement block that carries it; it changed when any of those blocks changed, or a block carrying it was added or removed. For each key present in both the run copy and the target copy of an exported or adopted change, the check SHALL classify: neither file changed → `untouched`; both → `correction`; only the requirement → `deviation`; only the entry → `evidence-only`, reported as `W_HANDOFF_SPEC_STALE` unless only its `Citation:` line changed.

#### Scenario: A correction edits both files

- **WHEN** the operator changes RULE-001's `Then:` line and its requirement's scenario
- **THEN** RULE-001 is classified `correction` with no finding

#### Scenario: Fixed evidence leaves a stale spec

- **WHEN** the operator changes RULE-002's `Then:` line and leaves its requirement unchanged
- **THEN** RULE-002 is classified `evidence-only` and `W_HANDOFF_SPEC_STALE` names it

#### Scenario: A citation-only fix is not a stale spec

- **WHEN** the operator changes only RULE-012's acceptance `Citation:` line, to `conduit/user/views.py:57-66`, updates its `**Legacy**:` line to match, and leaves its requirement text unchanged
- **THEN** RULE-012 is classified `evidence-only` with its ranges checked, and `ds2 handoff check` reports neither `W_HANDOFF_SPEC_STALE` nor `W_SPEC_CITATION_DRIFT` for it

#### Scenario: A citation fix with a changed scenario still warns

- **WHEN** the operator changes both RULE-002's `Citation:` and `Then:` lines and leaves its requirement unchanged
- **THEN** RULE-002 is classified `evidence-only` and `W_HANDOFF_SPEC_STALE` names it
