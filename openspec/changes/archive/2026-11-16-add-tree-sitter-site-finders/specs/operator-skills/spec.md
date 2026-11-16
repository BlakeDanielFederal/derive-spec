## ADDED Requirements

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

## MODIFIED Requirements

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
