# project-setup Specification

## Purpose

Gives a first-time user one guided skill that takes a legacy repo from nothing to a working derive-spec project — tooling check, skill installation, configuration with sane defaults, and the initial entry-point scan — in either single-repo or split layout.

## Requirements

### Requirement: Setup skill is installed for every agent
`derive-spec init` SHALL install a `derive-spec-setup` skill for each selected agent
(Claude, Copilot, Codex), built from one shared asset through the existing registry so the
three flavors cannot drift, and re-running init MUST leave unchanged skills untouched via the
sha256 manifest.

#### Scenario: Fresh install in a target repo
- **WHEN** `derive-spec init --tools claude` runs in a repo with no installed skills
- **THEN** the setup skill appears alongside the other derive-spec skills and every file is recorded in the manifest

#### Scenario: Re-init is idempotent
- **WHEN** `derive-spec init --tools claude --force` runs over an existing installation
- **THEN** the setup skill content is identical to the packaged asset

### Requirement: Guided first-run sequence
The setup skill SHALL direct the agent through, in order: a tooling check (`doctor`), skill
installation (`init`), path configuration (`configure --json`), and the entry-point scan
(`graph`), stopping with the reported error when any step fails rather than continuing.

#### Scenario: Doctor failure halts setup
- **WHEN** `doctor` reports a missing dependency
- **THEN** the skill's flow stops there and surfaces the doctor output instead of configuring paths

### Requirement: Single-repo defaults
When the skill runs unattached to any configured value, it MUST configure the legacy source
repo as the repository it is running in (`source_root` unset) and MUST set `output_dir` to
`docs` in that repository, so extracted specs land under `docs/` by default.

#### Scenario: Defaults in a standalone legacy repo
- **WHEN** the skill runs in a legacy repo with no existing `derive-spec.yaml`
- **THEN** afterwards the yaml sets `output_dir: docs` and no `source_root`, and evidence paths resolve to the repo itself

### Requirement: Modulith detection drives archmap import
The skill SHALL attempt architecture-map import only when a target/Modulith checkout is
present or a `target_root` is configured; in a repo with no `@ApplicationModule` packages it
MUST record that the step was skipped (not failed) and proceed.

#### Scenario: Legacy monolith with no modules
- **WHEN** the skill runs in a Spring repo with no Modulith annotations and no `--modulith` path
- **THEN** setup completes with archmap import recorded as skipped and the entry-point scan still runs

### Requirement: Existing configuration is never clobbered
The skill's configuration step MUST preserve any path the user already set (either
`source_root` or `target_root` in an existing `derive-spec.yaml`), applying only the defaults
the repo lacks.

#### Scenario: Preconfigured split layout untouched
- **WHEN** the skill runs in a workspace whose yaml already sets `source_root` to a legacy repo
- **THEN** the existing `source_root` survives and only the missing keys are defaulted