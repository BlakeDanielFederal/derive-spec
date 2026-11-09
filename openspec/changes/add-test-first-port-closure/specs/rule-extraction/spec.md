# Spec Delta

## MODIFIED Requirements

### Requirement: The run-start fingerprint is kept
The source fingerprint recorded when a run starts SHALL stay its fingerprint, and SHALL include the legacy repo's git commit and whether its work tree was dirty when the source is a git work tree (empty otherwise). Every later extract invocation over the run SHALL compare the current tree with that fingerprint and warn `W_SOURCE_CHANGED` while the two differ.

#### Scenario: Two resumes after the source changed
- **WHEN** the source changes after a run starts and `ds2 extract <src> --output <out> --resume` runs twice
- **THEN** both invocations warn `W_SOURCE_CHANGED`, and `state.json` keeps the run-start `manifestSha`

#### Scenario: The commit is recorded once
- **WHEN** `ds2 run <src>` starts over a git work tree at commit `abc1234` with uncommitted edits, and the repo is later committed and the run resumed
- **THEN** `state.json`'s `sourceSnapshot` keeps `commit: abc1234…` and `dirty: true`

#### Scenario: A plain directory records no commit
- **WHEN** `ds2 run <src>` starts over a directory that is not a git work tree, or `git` is not installed
- **THEN** `sourceSnapshot.commit` is empty, `dirty` is false, and no finding is reported

## ADDED Requirements

### Requirement: Rule cards carry an anchor
The extractor prompts SHALL ask for an `anchor` per rule — the function, method or class enclosing the cited lines, or empty at module level — and rule cards SHALL carry it. The referee SHALL see each card's anchor and MAY return a `correctedAnchor`, which replaces it on a confirmed or re-cited rule. BUSINESS_RULES.md SHALL render it as an `Anchor:` line, and the acceptance entry and scenario SHALL carry it; the `### RULE-NNN:` heading contract SHALL be unchanged.

#### Scenario: An anchor flows to the acceptance entry
- **WHEN** an extractor returns a rule with `anchor: "UserSchema.clean"` and the referee confirms it
- **THEN** the rule's card in BUSINESS_RULES.md has an `Anchor: UserSchema.clean` line and `ds2 parity prepare` writes `Anchor: UserSchema.clean` under the entry's `Citation:` line

#### Scenario: A missing anchor is not a repair
- **WHEN** an extractor reply omits `anchor` on a rule
- **THEN** the reply validates, the card carries an empty anchor, and no repair attempt is spent

#### Scenario: Anchor text is data
- **WHEN** a returned anchor holds a newline or a fence marker
- **THEN** it is rendered on one line with the markers removed, like every other mined field
