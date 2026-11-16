# operator-skills Specification

## Purpose
The Claude Code skills that move an operator through the derive-spec pipeline, from an
empty workspace to proposals handed off into the target — shipped inside the ds2
package, installed into a workspace's `.claude/skills/` by the CLI, and written so that
every skill orchestrates the CLI, asks a person every question before the proposals are
drafted, and stops before tokens are spent or something cannot be undone.

## Requirements

### Requirement: Eleven skills ship with the package
The package SHALL bundle `ds2-setup`, `ds2-extract`, `ds2-sites`, `ds2-legacy-check`, `ds2-review`, `ds2-draft`, `ds2-prepare`, `ds2-handoff`, `ds2-adapters`, `ds2-status` and `ds2-tracker`, each as one `SKILL.md` whose frontmatter `name` equals its directory, whose `description` names the user phrases that trigger it, and whose `allowed-tools` lists `Bash(ds2:*)`, `Bash(uv run ds2:*)` and `Read` plus that skill's entries in the shipped tools table and nothing else.

#### Scenario: The bundle is complete and well-formed
- **WHEN** the shipped skills are enumerated
- **THEN** exactly those eleven names are present and each file's frontmatter parses with the matching `name`, a non-empty `description`, and the base tools plus its table entries

#### Scenario: Only the legacy check may run the harness
- **WHEN** the allowed tools of every shipped skill are read
- **THEN** only `ds2-legacy-check` lists the `.derive-spec/parity/harness.py` commands and only `ds2-adapters` lists edits under `.derive-spec/parity/adapters/`

### Requirement: The skills form one chain ending at handoff
The eight chain skills SHALL hand off in this order: `ds2-setup`, `ds2-extract`, `ds2-sites`, `ds2-legacy-check`, `ds2-review`, `ds2-draft`, `ds2-prepare`, `ds2-handoff`; each SHALL end by naming the next, `ds2-sites` also naming `ds2-review` for when the legacy app cannot run. `ds2-status` SHALL name the skill that continues a run from its state. No skill SHALL route to every other skill as a front door.

#### Scenario: Following the hand-offs
- **WHEN** the lint follows each chain skill's hand-off starting at `ds2-setup`
- **THEN** it visits the eight chain skills in order and ends at `ds2-handoff`, which names openspec's apply flow in the target as what comes next

#### Scenario: A run that stopped after grouping
- **WHEN** `ds2-status` reads a run whose extract and group stages are done and that has no `analysis/sites.json`
- **THEN** its text has it name `ds2-sites` as the skill that continues the run

### Requirement: Every answer comes before drafting
`ds2-extract` SHALL run `extract` and then `group` and stop before `propose`. `ds2-draft` SHALL, before calling `propose`, report the open decision sites, the rules whose current legacy evidence contradicts them with no answer, and the unanswered packet items, and ask whether to draft anyway.

#### Scenario: Drafting with open questions
- **WHEN** `ds2-draft` starts over a run with 3 open sites and 2 unanswered packet items
- **THEN** its text has it name both counts and ask before the `ds2 propose` call

#### Scenario: An outage during extraction
- **WHEN** `ds2 extract` stops with `E_RUNNER_UNAVAILABLE`
- **THEN** `ds2-extract`'s text has it continue that stage with `ds2 extract <source> --output <run> --resume`, never `ds2 resume`, which would go on to draft

### Requirement: Skills name only real commands and codes
Every shipped skill SHALL reference only `ds2` commands, subcommands and flags that the installed CLI's help tree defines and only finding codes ds2 registers, and SHALL not mention `--force`, `handoff export`, `harness.py` or `parsers install` in a paragraph without a confirmation word (`confirm`, `ask`, `popup`).

#### Scenario: A flag the CLI does not have
- **WHEN** a skill text says `ds2 run --fast`
- **THEN** the skills lint fails naming the skill and `--fast`

#### Scenario: A code ds2 does not have
- **WHEN** a skill text explains `W_SITE_OPEN`
- **THEN** the skills lint fails naming the skill and `W_SITE_OPEN`

#### Scenario: Force without a confirmation
- **WHEN** a skill paragraph reads "run `ds2 extract <src> --force` to start over" with no confirmation word
- **THEN** the skills lint fails naming the skill and the paragraph

#### Scenario: A grammar install without a confirmation
- **WHEN** a skill paragraph reads "run `ds2 sites parsers install <run>`" with no confirmation word
- **THEN** the skills lint fails naming the skill and the paragraph

### Requirement: Install writes the skills and remembers them
`ds2 skills install [--into <dir>] [--json]` SHALL write each shipped skill to `<dir>/.claude/skills/<name>/SKILL.md` (`<dir>` from `--into`, else `skills.into`, else the current directory), record each written file's sha256 in `<dir>/.derive-spec/skills.json`, exit 0, and under `--json` list `written`, `kept` and `unchanged` paths.

#### Scenario: A fresh workspace
- **WHEN** `ds2 skills install --into ws --json` runs where `ws/.claude` does not exist
- **THEN** eleven `SKILL.md` files exist under `ws/.claude/skills/ds2-*/`, `ws/.derive-spec/skills.json` records eleven hashes, and the payload lists eleven `written` paths

#### Scenario: The directory from the config file
- **WHEN** `conf/derive-spec.yaml` sets `skills.into: ../ws` and `ds2 skills install --config conf/derive-spec.yaml` runs from elsewhere
- **THEN** the skills are written under `ws/.claude/skills/`, the path resolved against `conf/`

### Requirement: An edited skill is kept, an untouched one upgraded
On a later install, a file whose bytes match the record SHALL be replaced by the shipped text when it differs (and counted `unchanged` when it does not), a skill with no file SHALL be written, and a file whose bytes differ from the record SHALL be kept with `W_SKILLS_KEPT` naming it (exit 1).

#### Scenario: The operator edited one skill
- **WHEN** `ds2-review/SKILL.md` was edited after install and `ds2 skills install --into ws` runs with a newer shipped `ds2-draft`
- **THEN** `ds2-review` keeps its bytes and is reported `kept` with `W_SKILLS_KEPT`, `ds2-draft` is replaced, the other nine are `unchanged`, and the command exits 1

#### Scenario: A skill added by a newer ds2
- **WHEN** the record lists ten skills and the package ships eleven
- **THEN** the eleventh is written and recorded, and nothing else changes

### Requirement: List shows the shipped set and its state
`ds2 skills list [--into <dir>] [--json]` SHALL show each shipped skill and, when `<dir>/.claude/skills/` exists, its state: `absent`, `installed` (bytes equal the shipped text), `outdated` (bytes equal the record but not the shipped text), or `edited` (bytes differ from the record). It SHALL write nothing.

#### Scenario: Mixed states
- **WHEN** one skill was edited, one is missing, one is from an older package and eight are current
- **THEN** `ds2 skills list --into ws --json` reports `edited`, `absent`, `outdated` and eight `installed`, and `ws` keeps every sha256

### Requirement: Skills orchestrate; the CLI writes
No shipped skill SHALL direct writing a run output, a target's changes, `tests/acceptance.md`, `tests/test-plan.md` or `.derive-spec/`, except `ds2-adapters` editing `.derive-spec/parity/adapters/` files that `generated.json` does not list, and `ds2-setup` and `ds2-sites` editing `derive-spec.yaml` after showing the change and getting a yes. No skill SHALL read, print or write a database URL.

#### Scenario: The review skill records answers through the CLI
- **WHEN** `ds2-review` is read
- **THEN** every disposition it records is a `ds2 packet set` command, and it names no edit to `DISPOSITION_PACKET.md` or `dispositions.json`

#### Scenario: Adapter edits stay in their folder
- **WHEN** `ds2-adapters` is read
- **THEN** every file it edits is under `.derive-spec/parity/adapters/`, it excludes the files `generated.json` lists, and it takes database URLs only from `DS2_PARITY_LEGACY_DB` / `DS2_PARITY_MODERN_DB` at run time

### Requirement: Paid and irreversible steps stop for a person
Before an `extract`, `group`, `propose`, `--redraft`, `acts draft` or `resume` call a skill SHALL state the runner, the model and, when a sibling run's `ds2 status --json` carries `costByTemplate`, that run's cost for the stage, and wait for a yes. Skills SHALL confirm before `--force`, `handoff export`, a harness run, and a `--interface` that contradicts a declared one.

#### Scenario: Starting extraction names the price
- **WHEN** `ds2-extract` is about to start a run next to a finished sibling run
- **THEN** its text has it state runner, model and the sibling's extract and group cost, and ask before the `ds2 extract` call

### Requirement: The legacy check names the database before the harness runs
`ds2-legacy-check` SHALL run the harness only from the run directory and only after a confirmation that names the declared legacy database the reset truncates and the number of acts, SHALL pipe the harness output into `ds2 acts record --stdin`, and SHALL treat `--coverage` and `--mutants` as separate confirmed runs.

#### Scenario: A first legacy-only run
- **WHEN** `ds2-legacy-check` is about to run the harness over a run declaring `parity.legacyDatabase: conduit_legacy` with 49 drafted acts
- **THEN** its text has it ask a confirmation naming `conduit_legacy` and 49 acts, then run `python .derive-spec/parity/harness.py analysis/legacy-check --legacy-only` piped into `ds2 acts record --stdin`

### Requirement: Every contradiction gets an answer
For each rule whose current legacy evidence is `contradicts`, `ds2-legacy-check` SHALL ask whether the act is wrong, the rule is wrong, or legacy has a bug the port fixes, and SHALL respectively fix the act through `ds2-adapters` and run it again, record `not-sure` with what legacy did as the note, or record `change` with a note, each through `ds2 packet set`. A `broken` result SHALL be treated as a wrong act.

#### Scenario: Legacy does what the rule does not say
- **WHEN** RULE-014 contradicts and the operator answers that the rule is wrong
- **THEN** the skill runs `ds2 packet set <run> RULE-014 not-sure --note "<what legacy did>"` and RULE-014's item in `ds2 packet items` carries that answer

### Requirement: Sites are triaged file by file
`ds2-sites` SHALL build the inventory with `ds2 sites build`, ask about open sites grouped by file, record a site, range or whole file the operator calls not a rule with `ds2 sites set … not-a-rule --note`, and list the sites left open as coverage gaps in its hand-off.

#### Scenario: A plumbing file
- **WHEN** `compat.py` holds four open sites and the operator calls the file plumbing
- **THEN** the skill runs one `ds2 sites set <run> compat.py not-a-rule --note "…"` and `ds2 sites status` no longer lists them as open

### Requirement: Setup writes only the keys the operator chose
`ds2-setup` SHALL never copy `derive-spec.yaml.example`; it SHALL write or extend `derive-spec.yaml` with only the keys the operator answered, show the text before writing, and check the result with `ds2 doctor --json`, explaining an `E_CONFIG` by the key it names.

#### Scenario: A derive-spec v1 config
- **WHEN** `ds2 doctor --json` exits with `E_CONFIG` naming `source_root`
- **THEN** the skill's text has it explain that the file is a derive-spec v1 config and offer to write a v2 file instead

### Requirement: The review skill serves one popup per flagged rule
`ds2-review` SHALL read `ds2 packet items <run> --json` and ask each item as one question — name, Given/When/Then, labels, carried answers and their agreement, and its legacy evidence — with the options keep, change, skip and not-sure, at most four per popup; it SHALL ask a note on change, skip or not-sure and record each answer with `ds2 packet set`. The markdown packet SHALL be offered only on request.

#### Scenario: Two flagged rules, one popup
- **WHEN** `packet items` returns two items
- **THEN** the skill's text has it ask both in one popup, follow up for notes, and run two `ds2 packet set` commands

### Requirement: The sites skill offers missing grammars after a confirmation
Before building the inventory, `ds2-sites` SHALL run `ds2 sites parsers <run> --json`. On `W_SITES_PARSER_MISSING` it SHALL ask a confirmation naming each missing language, its file count, the package and version, and the interpreter path, and only on a yes run `ds2 sites parsers install <run> --json`. On a no or `W_SITES_PARSER_INSTALL_FAILED` it SHALL build anyway and report the languages that fell back.

#### Scenario: Kotlin is missing
- **WHEN** `ds2 sites parsers <run> --json` reports `W_SITES_PARSER_MISSING` for `kotlin` with 30 files
- **THEN** the skill's text has it ask a confirmation naming `kotlin`, 30 files, the pinned package and the interpreter path, and run `ds2 sites parsers install <run> --json` only after a yes

#### Scenario: The operator declines
- **WHEN** the operator answers no to the install
- **THEN** the skill runs `ds2 sites build <run> --json` and reports that the Kotlin files are `uninventoried`

### Requirement: Grammar installs add no tool permission
`ds2-setup` SHALL say that `ds2-sites` may offer grammar installs and SHALL not install them itself. No skill SHALL gain an `allowed-tools` entry for grammar installs; they run only through `ds2`.

#### Scenario: Allowed tools are unchanged
- **WHEN** the allowed tools of every shipped skill are read after this change
- **THEN** each equals its value before this change, and neither `ds2-setup` nor `ds2-sites` lists a package-manager command
