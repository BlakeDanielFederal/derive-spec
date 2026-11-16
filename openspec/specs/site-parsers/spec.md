# site-parsers Specification

## Purpose
Which languages ds2 parses with tree-sitter for the decision-site inventory — core grammars that ship with every install, and on-demand grammars that ds2 maps but installs only when a run needs them — how an operator sees and installs the grammars a run's languages need, and how a missing, failed or unloadable grammar degrades instead of stopping the inventory.

## Requirements

### Requirement: Core grammars ship with every install
Every install of ds2 SHALL be able to parse Java, C#, Go, JavaScript, TypeScript (including TSX) and Ruby with tree-sitter without any further install step. Python SHALL continue to use its own syntax tree, not tree-sitter.

#### Scenario: A fresh install parses Java
- **WHEN** ds2 is installed with `uv sync` into an empty environment and `ds2 sites parsers <run> --json` runs over a run that mined `.java` files
- **THEN** the payload lists `java` with `source: core`, `installed: true`, and the grammar's package name and version

#### Scenario: Python is not listed as a tree-sitter language
- **WHEN** `ds2 sites parsers <run> --json` runs over a run that mined `.py` files
- **THEN** `python` is listed with finder `ast` and no grammar package

### Requirement: On-demand grammars are a closed, pinned set
ds2 SHALL ship node mappings for C, C++ and Kotlin whose grammar packages are not dependencies, each with one pinned package version. Only languages ds2 ships a mapping for SHALL be listed as on-demand or installable; a language with a mapping but no installed grammar SHALL use its line patterns if it has them, else be `uninventoried`.

#### Scenario: C without its grammar
- **WHEN** a run mined `billing/calc.c` and the C grammar is not installed, and `ds2 sites build <run> --json` runs
- **THEN** `billing/calc.c` is listed under `uninventoried` and the command reports `W_SITES_PARSER_MISSING` naming `c` and `ds2 sites parsers install`

#### Scenario: A language with no mapping is not offered
- **WHEN** a run mined `.rpgle` files and `ds2 sites parsers <run> --json` runs
- **THEN** `rpgle` files are counted under languages with no parser and no install is offered for them

### Requirement: Parsers lists what a run's languages would use
`ds2 sites parsers <run> [--json]` SHALL list each language among the files the run mined with its file count, its finder (`ast`, `tree-sitter`, `pattern` or none), its source (`core`, `on-demand` or none), whether its grammar is installed and loadable, the package and version, and the interpreter path ds2 runs in. It SHALL exit 1 with `W_SITES_PARSER_MISSING` while any on-demand language the run mined has no installed grammar, else 0. It SHALL write nothing.

#### Scenario: A mixed estate
- **WHEN** the run mined 120 `.java`, 30 `.kt` and 12 `.cbl` files and the Kotlin grammar is not installed
- **THEN** the payload lists `java` as `tree-sitter`/`core`/installed, `kotlin` as `on-demand`/not installed with its pinned package, `cobol` as `pattern` with no package, reports `W_SITES_PARSER_MISSING` naming `kotlin`, and exits 1

### Requirement: Install adds only the pinned grammars a run needs
`ds2 sites parsers install <run> [--json]` SHALL install, into the interpreter ds2 runs in, the pinned package of every on-demand language the run mined whose grammar is not installed, and nothing else. It SHALL never upgrade, downgrade or remove a package. After installing it SHALL load each grammar, report `installed` and `failed` per language, and exit 0 when every one loads. When nothing is missing it SHALL install nothing and exit 0.

#### Scenario: Kotlin is installed for a run that mined Kotlin
- **WHEN** the run mined `.kt` and `.java` files, the Kotlin grammar is missing, and `ds2 sites parsers install <run> --json` runs
- **THEN** only the pinned Kotlin grammar package is installed, the payload lists `kotlin` under `installed`, and the next `ds2 sites parsers <run>` exits 0

#### Scenario: Nothing to install
- **WHEN** every language the run mined is core, Python or has no mapping
- **THEN** `ds2 sites parsers install <run> --json` installs nothing, reports an empty `installed` list, and exits 0

### Requirement: Grammar failures degrade, never abort
A failed install SHALL be reported as `W_SITES_PARSER_INSTALL_FAILED` naming the language, the package and the installer's message, and SHALL exit 1. A grammar that is installed but cannot be loaded SHALL be reported by `ds2 sites build` and `ds2 sites parsers` as `W_SITES_PARSER_UNUSABLE`, and that language's files SHALL use its line patterns if it has them, else be `uninventoried`. Neither SHALL exit 2.

#### Scenario: No network
- **WHEN** `ds2 sites parsers install <run> --json` runs where the package index cannot be reached
- **THEN** it reports `W_SITES_PARSER_INSTALL_FAILED` naming each package it could not install, exits 1, and `ds2 sites build <run>` still writes the inventory

#### Scenario: A grammar built for another tree-sitter version
- **WHEN** the installed C grammar fails to load and `ds2 sites build <run> --json` runs over a run that mined `.c` files
- **THEN** the command reports `W_SITES_PARSER_UNUSABLE` naming `c`, writes the inventory, and lists the `.c` files under `uninventoried`
