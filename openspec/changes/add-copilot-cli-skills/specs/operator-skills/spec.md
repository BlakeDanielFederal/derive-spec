## ADDED Requirements

### Requirement: Skills install for the agent that runs them
`ds2 skills install` and `ds2 skills list` SHALL target `claude`, `copilot` or `both`, taken from `--agent`, else the config's `skills.agent`, else the agents whose copies the workspace's skills record holds, else `copilot`. When the target comes from the record, the commands SHALL warn `W_SKILLS_AGENT_UNSET` naming the agents and the `skills.agent` key. Any other `--agent` or `skills.agent` value SHALL be `E_CONFIG`, exit 2, before anything is written.

#### Scenario: A fresh workspace gets Copilot copies
- **WHEN** `ds2 skills install --into ws --json` runs where `ws` has no skills record and no config sets `skills.agent`
- **THEN** eleven `SKILL.md` files exist under `ws/.github/skills/ds2-*/`, none under `ws/.claude/skills/`, and no warning is reported

#### Scenario: An existing Claude workspace is not switched
- **WHEN** `ws/.derive-spec/skills.json` records eleven `.claude/skills/` copies, no config sets `skills.agent`, and `ds2 skills install --into ws --json` runs
- **THEN** the `.claude/skills/` copies are upgraded as before, nothing is written under `ws/.github/skills/`, `W_SKILLS_AGENT_UNSET` names `claude` and `skills.agent`, and the command exits 1

#### Scenario: Both agents
- **WHEN** `derive-spec.yaml` sets `skills.agent: both` and `ds2 skills install --into ws` runs
- **THEN** eleven copies exist under each of `ws/.claude/skills/` and `ws/.github/skills/`, and the record holds twenty-two hashes

### Requirement: Each agent's copy goes where that agent reads it
A Claude copy SHALL be written to `<dir>/.claude/skills/<name>/SKILL.md` with the `allowed-tools` of the Claude tools table. A Copilot copy SHALL be written to `<dir>/.github/skills/<name>/SKILL.md` with the same text except its `allowed-tools`, which SHALL be a comma-separated list from the Copilot tools table.

#### Scenario: Two copies, one body
- **WHEN** `ds2 skills install --agent both --into ws` runs
- **THEN** `ws/.claude/skills/ds2-review/SKILL.md` and `ws/.github/skills/ds2-review/SKILL.md` differ only in their `allowed-tools` line

### Requirement: The Copilot tools table grants what the Claude table grants
Every Copilot copy SHALL pre-approve `shell(ds2:*)`, `shell(uv run ds2:*)` and `read`. In addition, `ds2-setup` and `ds2-sites` SHALL pre-approve `write(derive-spec.yaml)`, `ds2-adapters` a `write` rule for `.derive-spec/parity/adapters/`, and `ds2-legacy-check` `shell(python .derive-spec/parity/harness.py:*)` and `shell(python3 .derive-spec/parity/harness.py:*)`. Nothing else SHALL be pre-approved.

#### Scenario: The Copilot setup skill
- **WHEN** `ds2 skills install --agent copilot --into ws` runs
- **THEN** `ws/.github/skills/ds2-setup/SKILL.md` has `allowed-tools: shell(ds2:*), shell(uv run ds2:*), read, write(derive-spec.yaml)` and the same body as the Claude copy

#### Scenario: Only the legacy check may run the harness under Copilot
- **WHEN** the Copilot allowed tools of every shipped skill are read
- **THEN** only `ds2-legacy-check` lists `harness.py` commands and only `ds2-adapters` lists a write under `.derive-spec/parity/adapters/`

### Requirement: Skill text names no single agent
The body of every shipped skill SHALL assume no particular agent: no "popup", and no "Claude Code" except in a sentence that also names Copilot CLI (as `ds2-setup`'s agent question does). Each question SHALL be worded as asking the operator, at most four questions at a time. The runner `claude` and its `claude -p` calls MAY be named.

#### Scenario: Setup names both agents
- **WHEN** `ds2-setup` asks "Claude Code, GitHub Copilot CLI, or both"
- **THEN** the skills lint passes that sentence

#### Scenario: A popup slips back in
- **WHEN** a shipped skill's body says "confirm in a popup"
- **THEN** the skills lint fails naming the skill and the word `popup`

### Requirement: Setup asks which agent runs the skills
When the config does not set `skills.agent`, `ds2-setup` SHALL ask whether the skills run in Claude Code, GitHub Copilot CLI or both, show the `skills.agent` line it would add to `derive-spec.yaml`, write it only after a yes, and then run `ds2 skills install --json`.

#### Scenario: A Copilot operator
- **WHEN** `derive-spec.yaml` has no `skills` section and the operator answers Copilot CLI
- **THEN** the skill's text has it show `skills:\n  agent: copilot`, add it after a yes, and run `ds2 skills install --json`

### Requirement: An agent no longer targeted keeps its copies
When copies exist for an agent that the install does not target, `ds2 skills install` SHALL neither write nor delete them, and SHALL warn `W_SKILLS_NOT_TARGETED` naming that agent and its directory. `ds2 skills list` SHALL report each such copy as `not-targeted`.

#### Scenario: A Claude workspace moves to Copilot
- **WHEN** `ws/.claude/skills/` holds eleven installed copies and `ds2 skills install --agent copilot --into ws` runs
- **THEN** eleven copies are written under `ws/.github/skills/`, the `.claude/skills/` files keep their bytes, `W_SKILLS_NOT_TARGETED` names `claude`, and `ds2 skills list --agent copilot --into ws --json` reports the Claude copies as `not-targeted`

## MODIFIED Requirements

### Requirement: Eleven skills ship with the package
The package SHALL bundle `ds2-setup`, `ds2-extract`, `ds2-sites`, `ds2-legacy-check`, `ds2-review`, `ds2-draft`, `ds2-prepare`, `ds2-handoff`, `ds2-adapters`, `ds2-status` and `ds2-tracker`, each as one `SKILL.md` whose frontmatter `name` equals its directory, whose `description` names the user phrases that trigger it, and whose `allowed-tools` lists `Bash(ds2:*)`, `Bash(uv run ds2:*)` and `Read` plus that skill's entries in the Claude tools table and nothing else. The shipped text SHALL be the Claude copy. The Copilot copy SHALL be derived from it at install time.

#### Scenario: The bundle is complete and well-formed
- **WHEN** the shipped skills are enumerated
- **THEN** exactly those eleven names are present and each file's frontmatter parses with the matching `name`, a non-empty `description`, and the base tools plus its table entries

#### Scenario: Only the legacy check may run the harness
- **WHEN** the allowed tools of every shipped skill are read
- **THEN** only `ds2-legacy-check` lists the `.derive-spec/parity/harness.py` commands and only `ds2-adapters` lists edits under `.derive-spec/parity/adapters/`

### Requirement: Install writes the skills and remembers them
`ds2 skills install [--into <dir>] [--agent <agent>] [--json]` SHALL write each shipped skill for each targeted agent to that agent's location under `<dir>` (`<dir>` from `--into`, else `skills.into`, else the current directory). It SHALL record each written file's sha256 in `<dir>/.derive-spec/skills.json` keyed by its workspace-relative path, exit 0, and under `--json` report the resolved `agent` and list `written`, `kept` and `unchanged` paths.

#### Scenario: A fresh workspace
- **WHEN** `ds2 skills install --into ws --agent claude --json` runs where `ws/.claude` does not exist
- **THEN** eleven `SKILL.md` files exist under `ws/.claude/skills/ds2-*/`, `ws/.derive-spec/skills.json` records eleven hashes, and the payload lists eleven `written` paths

#### Scenario: The directory from the config file
- **WHEN** `conf/derive-spec.yaml` sets `skills.into: ../ws` and `skills.agent: claude`, and `ds2 skills install --config conf/derive-spec.yaml` runs from elsewhere
- **THEN** the skills are written under `ws/.claude/skills/`, the path resolved against `conf/`

### Requirement: List shows the shipped set and its state
`ds2 skills list [--into <dir>] [--agent <agent>] [--json]` SHALL show each shipped skill and, for every agent location under `<dir>` that is targeted or holds a copy, that copy's state:
- `absent`: no copy at a targeted location
- `installed`: bytes equal the text rendered for that agent
- `outdated`: bytes equal the record but not the rendered text
- `edited`: bytes differ from the record
- `not-targeted`: a copy at the location of an agent the command does not target

It SHALL write nothing.

#### Scenario: Mixed states
- **WHEN** among the Claude copies one skill was edited, one is missing, one is from an older package and eight are current
- **THEN** `ds2 skills list --into ws --agent claude --json` reports `edited`, `absent`, `outdated` and eight `installed`, and `ws` keeps every sha256

### Requirement: The review skill serves one popup per flagged rule
`ds2-review` SHALL read `ds2 packet items <run> --json` and ask each item as one question — name, Given/When/Then, labels, carried answers and their agreement, and its legacy evidence — with the options keep, change, skip and not-sure, at most four questions at a time. It SHALL ask a note on change, skip or not-sure, and record each answer with `ds2 packet set`. The markdown packet SHALL be offered only on request.

#### Scenario: Two flagged rules, one popup
- **WHEN** `packet items` returns two items
- **THEN** the skill's text has it ask both together, follow up for notes, and run two `ds2 packet set` commands
