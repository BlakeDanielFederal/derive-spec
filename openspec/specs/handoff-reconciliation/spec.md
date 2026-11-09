# handoff-reconciliation Specification

## Purpose
Keeps a run and its handed-off target honest with each other: every port change in the target
is found, compared with what ds2 handed over, and each behavior's edits are classified as a
correction, a deviation, a refutation, an omission, or an addition — with citations checked
and trust tiers assigned, deterministically and with zero runner calls.

## Requirements

### Requirement: Port changes are discovered in the target
`ds2 handoff check` SHALL examine every directory under the target's `openspec/changes/` and `openspec/changes/archive/` whose `.openspec.yaml` names `legacy-port`, matching an archived `<date>-<change-id>` directory to its change id. A change listed in the run's handoff record is exported, or adopted when the record marks it adopted; any other is hand-written. Changes on other schemas SHALL be ignored.

#### Scenario: An archived change is still checked
- **WHEN** an exported change was archived in the target with `openspec archive <change-id> --yes`
- **THEN** `ds2 handoff check` reports it with location `archived` and classifies its keys as for an active change

#### Scenario: Target-only work is ignored
- **WHEN** the target holds a `spec-driven` change `add-ci-pipeline`
- **THEN** `ds2 handoff check` does not report it

### Requirement: Check resolves the pair from either end
`ds2 handoff check` SHALL accept either a run directory holding a handoff record or a target holding `.derive-spec/run.json`, and SHALL report the same result for both. A run without a handoff record, or a dangling pointer, SHALL be an `E_CONFIG` finding, exiting 2.

#### Scenario: Run and target give the same report
- **WHEN** `ds2 handoff check <run> --json` and `ds2 handoff check <target> --json` run back to back
- **THEN** both print the same payload

### Requirement: Run and target are read the same way
The run's frozen copy and the target copy SHALL be read by the same reading of requirement blocks and acceptance entries, with whitespace runs collapsed, so that a key counts as edited only when its normalized text differs.

#### Scenario: Re-wrapping is not an edit
- **WHEN** the operator re-wraps a requirement's description across different line breaks without changing its words
- **THEN** its key is classified `untouched`

### Requirement: Keys pair requirements with evidence
A requirement's keys SHALL be the comma-separated keys of the parenthesized suffix of its name — `(RULE-017)` or `(RULE-017, RULE-039)` — and an acceptance entry's key the `<KEY>` of its `## <KEY> — <name>` heading. A key MAY be carried by several requirements of a change and SHALL have exactly one entry.

#### Scenario: Shared and spanning keys pair cleanly
- **WHEN** a change holds the requirement `Only the author can update an article (RULE-017, RULE-039)` and two requirements suffixed `(RULE-023)`, and its acceptance file holds one entry each for RULE-017, RULE-023, and RULE-039
- **THEN** `ds2 handoff check` reports no `E_HANDOFF_KEY` for that change

### Requirement: Key errors are reported
Within a change, a requirement without a key, a key with two entries, a hand key not prefixed by its own change id, or a requirement key with no entry SHALL each be an `E_HANDOFF_KEY` finding naming the change and key.

#### Scenario: A requirement without a key is an error
- **WHEN** a target change holds a requirement named `Favorites count` with no parenthesized key
- **THEN** `ds2 handoff check` reports `E_HANDOFF_KEY` naming the change and the requirement

#### Scenario: A borrowed hand key is an error
- **WHEN** change `derive-article-comments` holds an entry keyed `derive-article-favorites/h1`
- **THEN** `ds2 handoff check` reports `E_HANDOFF_KEY` naming both change ids

### Requirement: Edits are classified by which file changed
A key's requirement side SHALL be every requirement block that carries it; it changed when any of those blocks changed, or a block carrying it was added or removed. For each key present in both the run copy and the target copy of an exported or adopted change, the check SHALL classify: neither file changed → `untouched`; requirement and entry changed → `correction`; only the requirement changed → `deviation`; only the entry changed → `evidence-only`, reported as `W_HANDOFF_SPEC_STALE`.

#### Scenario: A correction edits both files
- **WHEN** the operator changes RULE-001's `Then:` line and its requirement's scenario
- **THEN** RULE-001 is classified `correction` with no finding

#### Scenario: Fixed evidence leaves a stale spec
- **WHEN** the operator changes RULE-002's `Then:` line and leaves its requirement unchanged
- **THEN** RULE-002 is classified `evidence-only` and `W_HANDOFF_SPEC_STALE` names it

### Requirement: Deviations need their disposition
A key classified `deviation` SHALL be reported `W_HANDOFF_DEVIATION_UNBACKED` unless the run's dispositions store holds a latest `change` disposition for it.

#### Scenario: An unbacked deviation is flagged
- **WHEN** the operator edits RULE-003's requirement only and no disposition is recorded
- **THEN** RULE-003 is classified `deviation` and `W_HANDOFF_DEVIATION_UNBACKED` names it

#### Scenario: A backed deviation is clean
- **WHEN** a `change` disposition for RULE-003 is recorded with `ds2 packet set`
- **THEN** a repeated check classifies RULE-003 `deviation` with no finding

### Requirement: Removals are refutations or omissions
A key that no requirement carries any more and whose entry was removed SHALL be classified `refuted`. A key that no requirement carries any more while its entry remains SHALL be classified `omitted` and reported `W_HANDOFF_DEVIATION_UNBACKED` unless a latest `skip` disposition is recorded for it.

#### Scenario: A refuted rule leaves both files
- **WHEN** the operator deletes RULE-012's requirement and its acceptance entry
- **THEN** RULE-012 is classified `refuted` with no finding

#### Scenario: An omission needs a skip
- **WHEN** the operator deletes RULE-013's requirement and keeps its entry, with no disposition recorded
- **THEN** RULE-013 is classified `omitted` and `W_HANDOFF_DEVIATION_UNBACKED` names it

### Requirement: Additions are recognized
A key of the form `<change-id>/h<N>` present in the target copy and absent from the run copy SHALL be classified `added`, and every key of a hand-written port change SHALL be classified `added`.

#### Scenario: A missed rule added in place
- **WHEN** the operator adds requirement `Favorites survive unfavorite of another user (derive-article-favorites/h1)` and its acceptance entry
- **THEN** `derive-article-favorites/h1` is classified `added`

### Requirement: Citations are checked without runner calls

Every `Citation:` and `Also cited:` range of an entry classified `correction`, `evidence-only`, or `added` SHALL be checked: a relative path inside the legacy source root, naming an existing file, with `start` ≤ `end` ≤ its line count. Such an entry SHALL get tier `resolved` when all its ranges pass and `asserted` otherwise, with `W_CITATION_UNRESOLVED`; an `untouched` derived entry SHALL keep tier `verified`.

#### Scenario: A range past the end of file is unresolved
- **WHEN** an added entry cites `conduit/articles/models.py:103-900` and the file has 160 lines
- **THEN** the entry's tier is `asserted` and `W_CITATION_UNRESOLVED` names the key and range

#### Scenario: A path escaping the root is unresolved
- **WHEN** a corrected entry cites `../../etc/hosts:1-2`
- **THEN** the entry's tier is `asserted` and `W_CITATION_UNRESOLVED` names the key

#### Scenario: An also-cited range is checked too
- **WHEN** a corrected entry's `Citation:` resolves and its `Also cited:` names a file that does not exist
- **THEN** the entry's tier is `asserted` and `W_CITATION_UNRESOLVED` names the key and the also-cited range

### Requirement: The check payload
`ds2 handoff check [--change <change-id>] --json` SHALL print, per port change, its id, location (`active` or `archived`), origin (`exported`, `adopted`, or `hand-written`), and per key its classification and tier, plus counts per classification and the findings. It SHALL write nothing and exit 0 with no finding, 1 with findings, and 2 on setup errors.

#### Scenario: An untouched target is clean
- **WHEN** `ds2 handoff check` runs right after a handoff
- **THEN** every key is `untouched` with tier `verified`, there are no findings, no file's sha256 changes, and the command exits 0

### Requirement: A deleted export's keys are refuted
A change that the run's handoff record lists as exported or adopted, but which is found neither under the target's `openspec/changes/` nor under its archive, SHALL be reported as removed, and each key of its run copy SHALL be classified `refuted`, unless another port change of the target carries that key.

#### Scenario: An exported change deleted from the target
- **WHEN** the operator runs `rm -rf openspec/changes/derive-alpha` in the target, and its only key is RULE-002
- **THEN** `ds2 handoff check <target> --json` lists `derive-alpha` as removed, classifies RULE-002 `refuted`, and counts one refuted key

#### Scenario: A deleted change whose key moved
- **WHEN** `derive-alpha` was deleted after its RULE-002 requirement and entry were moved into `derive-beta`
- **THEN** RULE-002 is not classified `refuted`

### Requirement: Ranges fall back to the recorded commit

When a cited range fails against the working tree and `legacyCommit` is recorded, the check SHALL try the file as it was at that commit (`git show <commit>:<path>` under the legacy root) and count the range resolved when it passes there, marking it resolved at the commit in the check payload. With no recorded commit or no `git`, the working tree alone decides.

#### Scenario: A moved legacy file resolves at the recorded commit
- **WHEN** the legacy repo has since renamed `conduit/user/views.py`, `legacyCommit` names a commit where it had 80 lines, and a corrected entry cites `conduit/user/views.py:40-52`
- **THEN** the entry's tier is `resolved`, and the check payload marks the range as resolved at the commit

#### Scenario: No commit recorded, file gone
- **WHEN** `legacyCommit` is empty and a cited file no longer exists in the working tree
- **THEN** the entry's tier is `asserted` and `W_CITATION_UNRESOLVED` names the key and range

### Requirement: Entry readers accept anchor and other sightings

`read_entries` SHALL accept optional `Anchor:` and `Also cited:` lines after an entry's `Citation:` line, exposing them on the entry, and SHALL read an entry without them as before. Neither line SHALL enter the scenario hash or the pairing of keys.

#### Scenario: An entry with both lines pairs and hashes as before
- **WHEN** a derived entry gains `Anchor:` and `Also cited:` lines and nothing else changes
- **THEN** `ds2 handoff check` classifies it `untouched` and its scenario hash is unchanged
