# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
