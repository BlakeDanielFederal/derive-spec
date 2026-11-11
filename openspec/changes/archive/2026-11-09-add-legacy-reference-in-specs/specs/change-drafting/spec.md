# Spec Delta

## ADDED Requirements

### Requirement: Drafted requirements carry a legacy line per key

When ds2 writes a specs draft, it SHALL place one `**Legacy**:` line per key a requirement's name ends with, under the requirement's description and before its first scenario. The line SHALL name the rule's citation, its anchor when it has one, and its other cited ranges minus repeats of the citation, taken from the catalog and never from the draft. A key the change does not hold SHALL get no line, and a draft's own `**Legacy**:` lines SHALL be replaced.

#### Scenario: A rule with an anchor and another sighting

- **WHEN** a specs draft holds a requirement ending `(RULE-012)`, and RULE-012 cites `conduit/user/views.py:63-64` with anchor `update_user` and also cites `conduit/user/views.py:57-66`
- **THEN** the written spec holds ``**Legacy**: RULE-012 — `conduit/user/views.py:63-64` in `update_user`; also cited `conduit/user/views.py:57-66` `` between that requirement's description and its first scenario

#### Scenario: Two keys give two lines

- **WHEN** a requirement name ends with `(RULE-017, RULE-039)`
- **THEN** the written spec holds a `**Legacy**: RULE-017` line and then a `**Legacy**: RULE-039` line under that requirement, each followed by a blank line

#### Scenario: A repeated sighting is dropped

- **WHEN** RULE-005 cites `conduit/articles/views.py:118-120` and lists the same range as its only other sighting
- **THEN** RULE-005's line ends after its anchor, with no `also cited` part

#### Scenario: A module-level rule has no anchor part

- **WHEN** a rule's card has no anchor
- **THEN** its line holds the key and the backticked citation with no `in` part

#### Scenario: The drafter's own line does not survive

- **WHEN** a specs draft already holds a `**Legacy**:` line naming a range the catalog does not cite for that key
- **THEN** the written spec holds only ds2's line for that key

#### Scenario: The line is not requirement text

- **WHEN** a requirement whose description is 480 characters long gains its legacy line
- **THEN** `openspec validate <change> --strict` passes and the change's gate passes

### Requirement: Legacy lines change no drafting call

Every copy of a spec embedded in a drafting prompt SHALL leave out its `**Legacy**:` lines, so each drafting call's prompt and call key are the same as for a spec without them. A redrafted change SHALL replay every drafting call the journal holds for its prompts.

#### Scenario: The tasks prompt sees the spec as drafted

- **WHEN** `tasks.md` is drafted for a change whose written spec holds legacy lines
- **THEN** the tasks prompt's `SPECS` fence holds no `**Legacy**:` line, and the tasks call key equals the key of the same draft without legacy lines

#### Scenario: A redraft backfills the lines for free

- **WHEN** `ds2 propose <run> --only <slug> --redraft` runs over a run proposed before this change, with no disposition recorded since
- **THEN** no runner call is made, the change passes its gate again, and its spec holds a legacy line per key

#### Scenario: A finished run is not rewritten

- **WHEN** a run whose propose stage is done is resumed after this change
- **THEN** no drafting call is made and every spec file keeps its sha256
