# rule-grouping Specification

## Purpose
Governs the group stage's output: a partition of the confirmed rules into a bootstrap set and
capability groups. The partition is valid whenever the stage completes, and the stage reports
when the model's grouping had to be corrected or could not be used.

## Requirements

### Requirement: The fallback always ends in a valid partition
When the model's grouping still fails the partition check after its repairs, the mechanical fallback SHALL produce a partition in which:
- every confirmed rule is in exactly one group;
- every slug is unique;
- at most one group is the bootstrap group, and it comes first;
- every capability group holds at least two rules, unless the catalog holds fewer than two non-bootstrap rules.

It SHALL warn `W_GROUP_FALLBACK`.

#### Scenario: Two groups with one slug
- **WHEN** the grouping reply's two groups share the slug `payroll` on every attempt
- **THEN** GROUPINGS.json holds slugs `payroll` and `payroll-2`, every confirmed rule appears once, and the command warns `W_GROUP_FALLBACK`

#### Scenario: A rule listed twice
- **WHEN** the reply lists RULE-003 in two groups on every attempt
- **THEN** GROUPINGS.json lists RULE-003 in exactly one group

#### Scenario: Two bootstrap groups
- **WHEN** the reply marks two groups `bootstrap: true` on every attempt
- **THEN** GROUPINGS.json has exactly one bootstrap group, and it is first

### Requirement: The bootstrap set takes no feature rules
The fallback SHALL merge an undersized capability group into another capability group, never into the bootstrap group. A bootstrap set of one rule SHALL be kept as is.

#### Scenario: A capability singleton next to the setup group
- **WHEN** after repairs one capability group holds only RULE-002, and the only earlier group is the bootstrap group
- **THEN** RULE-002 is merged into a later capability group, and the bootstrap group's rule ids are unchanged

#### Scenario: A one-rule bootstrap selection
- **WHEN** the bootstrap selection call returns a single rule
- **THEN** GROUPINGS.json starts with a bootstrap group of that one rule, and no repair is spent on its size

### Requirement: An unusable partition stops the stage
If the partition check still fails after the fallback, `ds2 group` SHALL report `E_GROUP_PARTITION` naming each violation, SHALL record the group stage as failed, and SHALL exit 1. `ds2 propose` SHALL refuse to draft from that grouping.

#### Scenario: A violation the fallback cannot fix
- **WHEN** the final partition check reports a violation
- **THEN** `ds2 group <out> --resume --json` prints `E_GROUP_PARTITION` naming it and exits 1, and a later `ds2 propose <out> --resume` exits 2 without drafting
