# Spec Delta

## Purpose

The Claude Code skills that move an operator through the derive-spec pipeline — shipped
inside the ds2 package, installed into a workspace's `.claude/skills/` by the CLI, and
written so that every skill orchestrates the CLI, never the run's files, and stops for a
person before tokens are spent or something cannot be undone.

## ADDED Requirements

### Requirement: Eight run-side skills ship with the package
The package SHALL bundle `ds2-preflight`, `ds2-derive`, `ds2-status`, `ds2-review`, `ds2-redraft`, `ds2-prepare`, `ds2-handoff` and `ds2-tracker`, each as one `SKILL.md` whose frontmatter `name` equals its directory, whose `description` names the user phrases that trigger it, and whose `allowed-tools` lists `Bash(ds2:*)`, `Bash(uv run ds2:*)` and `Read`.

#### Scenario: The bundle is complete and well-formed
- **WHEN** the shipped skills are enumerated
- **THEN** exactly those eight names are present and each file's frontmatter parses with the matching `name`, a non-empty `description`, and the three allowed tools

### Requirement: Skills name only real commands
Every shipped skill SHALL reference only `ds2` commands, subcommands and flags that the installed CLI's help tree defines, and SHALL not mention `--force` or `handoff export` in a paragraph without a confirmation word (`confirm`, `ask`, `popup`).

#### Scenario: A flag the CLI does not have
- **WHEN** a skill text says `ds2 run --fast`
- **THEN** the skills lint fails naming the skill and `--fast`

#### Scenario: Force without a confirmation
- **WHEN** a skill paragraph reads "run `ds2 run <src> --force` to start over" with no confirmation word
- **THEN** the skills lint fails naming the skill and the paragraph

### Requirement: Install writes the skills and remembers them
`ds2 skills install [--into <dir>] [--json]` SHALL write each shipped skill to `<dir>/.claude/skills/<name>/SKILL.md` (default `<dir>`: the current directory), record each written file's sha256 in `<dir>/.derive-spec/skills.json`, exit 0, and under `--json` list `written`, `kept` and `unchanged` paths.

#### Scenario: A fresh workspace
- **WHEN** `ds2 skills install --into ws --json` runs where `ws/.claude` does not exist
- **THEN** eight `SKILL.md` files exist under `ws/.claude/skills/ds2-*/`, `ws/.derive-spec/skills.json` records eight hashes, and the payload lists eight `written` paths

### Requirement: An edited skill is kept, an untouched one upgraded
On a later install, a file whose bytes match the record SHALL be replaced by the shipped text when it differs (and counted `unchanged` when it does not), a skill with no file SHALL be written, and a file whose bytes differ from the record SHALL be kept with `W_SKILLS_KEPT` naming it (exit 1).

#### Scenario: The operator edited one skill
- **WHEN** `ds2-review/SKILL.md` was edited after install and `ds2 skills install --into ws` runs with a newer shipped `ds2-derive`
- **THEN** `ds2-review` keeps its bytes and is reported `kept` with `W_SKILLS_KEPT`, `ds2-derive` is replaced, the other six are `unchanged`, and the command exits 1

#### Scenario: A skill added by a newer ds2
- **WHEN** the record lists seven skills and the package ships eight
- **THEN** the eighth is written and recorded, and nothing else changes

### Requirement: List shows the shipped set and its state
`ds2 skills list [--into <dir>] [--json]` SHALL show each shipped skill and, when `<dir>/.claude/skills/` exists, its state: `absent`, `installed` (bytes equal the shipped text), `outdated` (bytes equal the record but not the shipped text), or `edited` (bytes differ from the record). It SHALL write nothing.

#### Scenario: Mixed states
- **WHEN** one skill was edited, one is missing, one is from an older package and five are current
- **THEN** `ds2 skills list --into ws --json` reports `edited`, `absent`, `outdated` and five `installed`, and `ws` keeps every sha256

### Requirement: Skills orchestrate; the CLI writes
No shipped skill SHALL direct writing or editing a file under a run output directory, a handed-off target's changes, `tests/acceptance.md`, `tests/test-plan.md` or `.derive-spec/`; every change to those SHALL go through a `ds2` command named in the skill.

#### Scenario: The review skill records answers through the CLI
- **WHEN** `ds2-review` is read
- **THEN** every disposition it records is a `ds2 packet set` command, and it names no edit to `DISPOSITION_PACKET.md` or `dispositions.json`

### Requirement: Paid and irreversible steps stop for a person
`ds2-derive` and `ds2-redraft` SHALL, before any `run`, `extract`, `group`, `propose` or `--redraft` call, state the runner, the model and — when a sibling run's `ds2 status --json` carries `costByTemplate` — that run's total cost, and wait for a yes. `ds2-derive`, `ds2-handoff` and `ds2-prepare` SHALL confirm before `--force`, `handoff export` and a `--interface` that contradicts a declared one.

#### Scenario: Starting a run names the price
- **WHEN** `ds2-derive` is about to start a run next to a finished sibling run
- **THEN** its text has it state runner, model and the sibling's total cost, and ask before the `ds2 run` call

### Requirement: The review skill serves one popup per flagged rule
`ds2-review` SHALL read `ds2 packet items <run> --json` and present each item as one question — name, Given/When/Then, the labels that flagged it, carried answers and whether they agree — with the options keep, change, skip and not-sure, at most four questions per popup; it SHALL ask for a note on change or skip and record each answer with `ds2 packet set <run> <key> <disposition> [--note]`. The markdown packet SHALL be offered only when the user asks for the file.

#### Scenario: Two flagged rules, one popup
- **WHEN** `packet items` returns two items
- **THEN** the skill's text has it ask both in one popup, follow up for notes on change/skip, and run two `ds2 packet set` commands
