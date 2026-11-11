# target-handoff Specification

## Purpose
Delivers a finished run into the modern target repo as a fully configured openspec
workspace — initialized for the operator's AI tool, carrying the port's context, the
`legacy-port` schema, every gate-passed change, the implementation index, and the parity
harness — linked back to the run and frozen there, so the port continues where the run
ended.

## Requirements

### Requirement: Handoff exports gate-passed changes
`ds2 handoff export <run> --into <target>` SHALL copy every gate-passed change of the run, whole, to `<target>/openspec/changes/<change-id>/`, with the copy's `.openspec.yaml` naming the `legacy-port` schema. The run's own change directories SHALL stay byte-for-byte unchanged.

#### Scenario: Gate-passed changes land in the target
- **WHEN** `ds2 handoff export <run> --into <target>` runs over a run with three gate-passed changes into a directory with no `openspec/`
- **THEN** the target holds those three change directories, each with `proposal.md`, `specs/`, `design.md`, `tasks.md`, `tests/acceptance.md`, and `parity/`, and each `.openspec.yaml` reads `schema: legacy-port`

#### Scenario: The run copy is untouched
- **WHEN** a handoff completes
- **THEN** every file under `<run>/openspec/changes/` has the same sha256 it had before the handoff

### Requirement: Exported acceptance files are editable evidence
In every exported change, `tests/acceptance.md` SHALL begin with a handoff banner naming `ds2 handoff` and the run id and stating that an entry is edited only to correct what legacy does; the target copy SHALL NOT carry the `DO NOT EDIT` prepare banner.

#### Scenario: The banner is re-stamped
- **WHEN** a change is exported
- **THEN** its target `tests/acceptance.md` starts with a banner naming `ds2 handoff` and the run id and contains no `DO NOT EDIT`, while the run copy keeps its `ds2 parity prepare` banner

### Requirement: Gate-failed changes are reported, not exported
A change whose gate did not pass SHALL NOT be exported, and each such change SHALL be named in a `W_HANDOFF_UNEXPORTED` warning.

#### Scenario: A failed gate stays behind
- **WHEN** a run holds two gate-passed changes and one gate-failed change and handoff runs
- **THEN** the target gains the two gate-passed changes and the output carries one `W_HANDOFF_UNEXPORTED` naming the gate-failed change

### Requirement: Handoff refuses an unready run
Handoff SHALL refuse, writing nothing and exiting 2, when the run's catalog is partial (`E_EXTRACT_PARTIAL`), and when the run has no gate-passed change or a gate-passed change lacks its `tests/acceptance.md` or `parity/scenarios.json` (`E_HANDOFF_UNPREPARED`, naming `ds2 parity prepare`).

#### Scenario: A mid-run checkpoint is refused
- **WHEN** handoff runs over a run whose `analysis/rules_result.json` is a partial checkpoint
- **THEN** it exits 2 with `E_EXTRACT_PARTIAL` and the target is unchanged

#### Scenario: An unprepared run is refused
- **WHEN** handoff runs over a run whose gate-passed changes have no `tests/acceptance.md`
- **THEN** it exits 2 with `E_HANDOFF_UNPREPARED` naming `ds2 parity prepare <run>` and the target is unchanged

### Requirement: Handoff refuses an unusable target
Handoff SHALL refuse with `E_HANDOFF_TARGET`, writing nothing and exiting 2, when the target is not an existing directory, when it is the run directory or lies inside it or contains it, when the target's `.derive-spec/run.json` names a different run, or when the run's handoff record names another target and this target has no pointer to the run.

#### Scenario: A missing target is refused
- **WHEN** `ds2 handoff export <run> --into ./does-not-exist` runs
- **THEN** it exits 2 with `E_HANDOFF_TARGET` and creates no directory

#### Scenario: A target linked to another run is refused
- **WHEN** a target's `.derive-spec/run.json` names run `run-A` and handoff runs from run `run-B`
- **THEN** it exits 2 with `E_HANDOFF_TARGET` naming both runs

#### Scenario: A second target is refused
- **WHEN** a run was handed off into target `A` and `ds2 handoff export <run> --into B` runs for a directory `B` with no `.derive-spec/run.json`
- **THEN** it exits 2 with `E_HANDOFF_TARGET` naming `A`, and `B` is unchanged

### Requirement: Handoff requires a supported openspec
Handoff SHALL refuse, writing nothing and exiting 2, with `E_OPENSPEC_MISSING` when the openspec CLI is absent and with `E_OPENSPEC_VERSION` when its reported version is older than 1.15.0.

#### Scenario: An old openspec is refused
- **WHEN** `openspec --version` reports `1.14.0` and handoff runs
- **THEN** it exits 2 with `E_OPENSPEC_VERSION` naming `1.14.0` and the floor `1.15.0`

### Requirement: The target is initialized once
When the target has no `openspec/` directory, handoff SHALL run `openspec init` on it with the `core` profile, no animation, no Copilot cloud files, and the tools from `--tools`, defaulting to the tool matching the run's runner type (`claude`, `codex`, `gemini`, `github-copilot`; `none` for a custom runner). A target that already has `openspec/` SHALL NOT be re-initialized.

#### Scenario: A claude run initializes claude skills
- **WHEN** handoff runs without `--tools` from a run whose runner type is `claude` into a target with no `openspec/`
- **THEN** the target gains `openspec/specs/`, `openspec/changes/archive/`, and `.claude/skills/openspec-apply-change/SKILL.md`

#### Scenario: An initialized target is not re-initialized
- **WHEN** handoff runs into a target that already holds `openspec/`
- **THEN** `openspec init` is not run and the target's existing skills and specs are unchanged

### Requirement: The target context describes the port
Handoff SHALL ensure the target `openspec/config.yaml` has `schema: spec-driven` and a `context` naming the legacy system, the run id, the target stack or that it is still open, `openspec/target-architecture.md` when exported, the evidence-key convention, `.derive-spec/run.json` as where the legacy source root is recorded, and the parity closure rule.

#### Scenario: A fresh target gets the port context
- **WHEN** handoff initializes a target from a run with target stack `Go 1.23, Gin and GORM`
- **THEN** `openspec/config.yaml` reads `schema: spec-driven` and its `context` names the system, the run id, `Go 1.23, Gin and GORM`, `RULE-NNN`, `.derive-spec/run.json`, and the `same`/`meets`/`expected_diff` closure rule

### Requirement: Operations guidance names the parity loop

Handoff SHALL ensure the target config's `operations.apply.guidance` names working in `openspec/INDEX.md` order, writing each ledger row's test red before its implementation, the harness command, and piping its output to `ds2 parity record --stdin .`, and that `operations.archive.guidance` names archiving a `legacy-port` change only when `ds2 parity status .` reports no missing verdict and no open test-plan row for it. The `rules:` map SHALL gain no entry.

#### Scenario: Apply instructions carry the guidance
- **WHEN** `openspec instructions apply --change <exported-change> --json` runs in a handed-off target
- **THEN** its operation guidance names `openspec/INDEX.md`, `tests/test-plan.md`, `python .derive-spec/parity/harness.py`, and `ds2 parity record --stdin .`, and `openspec instructions archive --change <exported-change> --json` names `ds2 parity status .` and the open-row condition

#### Scenario: An earlier target gains only the new entries
- **WHEN** `ds2 handoff export` runs again into a target whose config already holds the version-1 guidance entries
- **THEN** the missing entries are appended and the existing ones keep their text

### Requirement: An edited target config keeps its edits
A config key handoff would write that already holds a value SHALL be kept and reported in a `W_HANDOFF_KEPT` warning; guidance entries SHALL be appended without duplicating an entry already present; the comments `openspec init` wrote SHALL survive.

#### Scenario: A hand-written context survives
- **WHEN** the target config already has a `context` the operator wrote and handoff runs
- **THEN** the context is unchanged, a `W_HANDOFF_KEPT` names `context`, and the guidance entries are still added

#### Scenario: A repeated handoff adds no duplicates
- **WHEN** handoff runs twice into the same target
- **THEN** each guidance entry appears exactly once in `openspec/config.yaml`

### Requirement: The schema is installed and kept when edited
Handoff SHALL install the bundled `legacy-port` schema under `<target>/openspec/schemas/legacy-port/`. A target copy whose files match the last exported copy SHALL be replaced by the bundled one; a copy edited in the target SHALL be kept and reported in `W_HANDOFF_KEPT`.

#### Scenario: An edited schema survives
- **WHEN** the operator edited `openspec/schemas/legacy-port/templates/acceptance.md` in the target and handoff runs again
- **THEN** the edited file is unchanged and a `W_HANDOFF_KEPT` names it

### Requirement: Exported changes are write-once
A change directory that already exists in the target SHALL never be overwritten or merged; the only writes into one are the schema line and the acceptance banner of a change being adopted. A repeated handoff SHALL export only change ids not yet in the target and list the rest as kept.

#### Scenario: An in-place fix survives a repeated handoff
- **WHEN** the operator edits a requirement in an exported change and handoff runs again
- **THEN** the edit is unchanged, the change is listed as kept, and the command exits 0

#### Scenario: A newly passed change is exported later
- **WHEN** a change that failed its gate at the first handoff is repaired, passes, is prepared, and handoff runs again
- **THEN** only that change is exported and the earlier exports are listed as kept

### Requirement: The index and architecture are exported
Handoff SHALL export the run's `openspec/INDEX.md` to the target's `openspec/INDEX.md`, replacing a target copy only when it is unedited since the last handoff, and SHALL write the run's target architecture document, when the run has one, to `openspec/target-architecture.md` when that file is absent.

#### Scenario: An edited index is kept
- **WHEN** the operator edited the target's `openspec/INDEX.md` and a later handoff exports a new change
- **THEN** the target index is unchanged and a `W_HANDOFF_KEPT` names it

### Requirement: The harness is exported write-once
Handoff SHALL write each parity harness and adapter file that is absent from `<target>/.derive-spec/parity/`. A target set whose harness and adapters are all texts ds2 shipped SHALL be replaced with the current templates for the target's interface (its own declaration, else the run's). Otherwise handoff SHALL keep the whole set and warn `W_PARITY_HARNESS_KEPT` naming each edited file, unless the harness is already that template.

#### Scenario: A filled-in adapter survives
- **WHEN** the operator filled in `.derive-spec/parity/adapters/` files in a target whose harness an earlier ds2 shipped, and handoff runs again
- **THEN** those files are unchanged and are listed as kept, and handoff warns `W_PARITY_HARNESS_KEPT` naming them

#### Scenario: Filled adapters under the current harness raise no warning
- **WHEN** the target's harness is the current template for its interface, the operator filled in its adapters, and handoff runs again
- **THEN** those files are unchanged and are listed as kept, and handoff reports no `W_PARITY_HARNESS_KEPT`

#### Scenario: An unedited exported harness follows the run
- **WHEN** the target holds the harness and adapters exactly as an earlier handoff exported them, the run was since prepared with `--interface http`, and handoff runs again
- **THEN** the target's harness and stub adapters are byte-identical to the run's, and each is listed as written

### Requirement: The run records the handoff
Handoff SHALL write `<run>/.derive-spec/handoff.json` with the target path, run id, exported change ids, the schema name and version, the openspec version, the tools, the time, and a sha256 per exported file. A repeated handoff SHALL extend the record and never drop an earlier export.

#### Scenario: The record names every exported file
- **WHEN** handoff exports two changes
- **THEN** `handoff.json` lists both change ids and carries one sha256 for every file written under their target change directories

### Requirement: The target points back to the run

Handoff SHALL write `<target>/.derive-spec/run.json` with the run path, run id, legacy source root, and the legacy commit recorded at run start (`legacyCommit`, empty when the source was not a git work tree), and SHALL ensure the target's `.gitignore` lists `.derive-spec/run.json`. No other file handoff writes into the target SHALL contain the run path or the legacy source root.

#### Scenario: Machine-local paths stay out of committed files
- **WHEN** handoff completes
- **THEN** `.derive-spec/run.json` holds the run path, legacy source root and `legacyCommit`, `.gitignore` lists it, and no other file handoff wrote contains either path

#### Scenario: A run without a recorded commit
- **WHEN** a run started before commits were recorded is exported
- **THEN** `.derive-spec/run.json` carries `legacyCommit: ""` and the export reports no finding for it

### Requirement: A handed-off run cannot be restarted
Once a run has a handoff record, `--force` on `ds2 run`, `ds2 extract`, `ds2 group`, or `ds2 propose` over that run SHALL be refused with `E_HANDOFF_FROZEN`, exiting 2 and discarding nothing; `--resume` SHALL behave as before.

#### Scenario: A forced redraft is refused
- **WHEN** `ds2 propose <run> --force` runs over a handed-off run
- **THEN** it exits 2 with `E_HANDOFF_FROZEN`, naming a new output directory as the way to re-derive, and the run is unchanged

### Requirement: The export is gated by openspec
After writing, handoff SHALL run `openspec schema validate legacy-port` and `openspec validate <change> --strict` in the target for every change exported in that invocation; each failure SHALL be an `E_GATE_FAILED` finding naming the change or schema, the written files SHALL be kept, and the command SHALL exit 1.

#### Scenario: A clean export passes the gate
- **WHEN** handoff exports changes that passed their gate in the run
- **THEN** the schema validates, every exported change validates strictly in the target, and the command exits 0

### Requirement: The handoff payload
`ds2 handoff export --json` SHALL print the target, the run id, the exported, adopted, kept, and unexported change ids, the written files, and the findings; it SHALL exit 0 when no finding is an error, 1 on gate failures, and 2 on refusals.

#### Scenario: A repeated handoff is a clean no-op
- **WHEN** handoff runs a second time with nothing new to export
- **THEN** the payload lists no exported change, lists every earlier change as kept, and the command exits 0

### Requirement: Handoff commands form a group
`ds2 handoff` SHALL be a command group whose subcommands are `export` (copying a run into a target) and `check` (reconciling a target with its run); invoking `ds2 handoff <run> --into <target>` without a subcommand SHALL be a usage error that exits 2 and writes nothing.

#### Scenario: The group lists its subcommands
- **WHEN** `ds2 handoff --help` runs
- **THEN** its output lists `export` and `check`

#### Scenario: The old form is refused
- **WHEN** `ds2 handoff <run> --into <target>` runs
- **THEN** it exits 2 and the target and the run are unchanged

### Requirement: Changes already in the target are adopted
When `ds2 handoff export` finds a gate-passed change of the run already present in the target — under `openspec/changes/<change-id>/` or `openspec/changes/archive/<date>-<change-id>/` — that the run's handoff record does not list, it SHALL adopt it: rewrite only the schema line of its `.openspec.yaml` to `legacy-port` (keeping every other key) and add it to the record marked adopted, with the sha256 of each of its files after adoption. Beyond that, only its acceptance banner SHALL be written.

#### Scenario: A hand-copied port is adopted
- **WHEN** a target already holds `derive-article-comments` (active, `schema: spec-driven`) and `archive/2026-11-04-derive-article-tagging`, neither listed in the run's record, and `ds2 handoff export <run> --into <target>` runs
- **THEN** both `.openspec.yaml` files read `schema: legacy-port` with their `created` dates kept, the record lists both as adopted, the payload lists them under adopted, and every file other than `.openspec.yaml` and `tests/acceptance.md` in both directories keeps its sha256

#### Scenario: Adoption happens once
- **WHEN** handoff runs again over the same target
- **THEN** both changes are listed as kept, not adopted, and nothing in them is written

### Requirement: Config edits never leave an unparseable config
Every edit handoff makes to the target's `openspec/config.yaml` SHALL leave a file that parses to exactly the intended merge of the old config and handoff's keys. When an edit cannot be written that way, handoff SHALL leave the config byte-identical and warn `W_HANDOFF_KEPT` naming each key it did not write.

#### Scenario: A flow-style operations block
- **WHEN** the target config is `schema: spec-driven` followed by `operations: {` on its own line, an `apply: {guidance: [x]}` line, and a closing `}`, and handoff runs
- **THEN** the config still parses afterwards, holding the appended guidance, or keeps its sha256 with `W_HANDOFF_KEPT` naming `operations`

#### Scenario: A document-end marker
- **WHEN** the target config ends with a `...` line and handoff adds `context`
- **THEN** the written config parses, and its `context` is the one handoff wrote

### Requirement: Absent harness files follow the run's set
For a harness or adapter file absent from the target, handoff SHALL write the current template for the target's interface when every harness and adapter file of the run is a text ds2 shipped, and the run's file as the run holds it otherwise.

#### Scenario: A first export installs the target's templates
- **WHEN** a run whose harness and stub adapters are an older shipped set is exported for the first time into a target whose config declares `parity.interface: http`
- **THEN** the target's harness and adapters are the current HTTP templates

#### Scenario: A first export keeps a filled set whole
- **WHEN** a run whose adapters were filled in by the operator is exported for the first time
- **THEN** the target's harness and adapters are byte-identical to the run's

### Requirement: An adopted change's acceptance banner is re-stamped
When an adopted change's `tests/acceptance.md` begins with the `ds2 parity prepare` banner, handoff SHALL replace that banner with the handoff banner exported changes carry, and SHALL write no other line of the file.

#### Scenario: A hand-copied change still carries the prepare banner
- **WHEN** a target holds `derive-article-comments`, copied by hand from the run with its `DO NOT EDIT` prepare banner, and `ds2 handoff export <run> --into <target>` adopts it
- **THEN** its `tests/acceptance.md` starts with the handoff banner naming the run id, contains no `DO NOT EDIT`, and every line after the banner is unchanged

### Requirement: The exported ledger is write-once

`ds2 handoff export` SHALL copy each exported change's `tests/test-plan.md` with the change and SHALL never overwrite one already in the target; a change exported before the ledger existed SHALL gain one only through `ds2 parity prepare <target>`.

#### Scenario: A filled ledger survives a re-export
- **WHEN** the implementer has filled rows in a target change's `tests/test-plan.md` and `ds2 handoff export` runs again
- **THEN** the target's ledger keeps its sha256 and the export reports the change as kept

### Requirement: The schema upgrade reaches untouched targets

A target whose installed `legacy-port` copy matches what handoff last wrote SHALL receive version 2 on the next export; a target whose copy was edited SHALL keep it with `W_HANDOFF_KEPT`, and its changes SHALL still validate and reconcile.

#### Scenario: An untouched copy is upgraded
- **WHEN** `ds2 handoff export` runs into a target whose schema files match the record's hashes
- **THEN** `openspec schema validate legacy-port` in the target reports version 2 valid and `openspec status` for an exported change lists `test-plan` and `verify`

#### Scenario: An edited copy stays
- **WHEN** the target's `schema.yaml` was hand-edited
- **THEN** the export keeps every schema file, reports `W_HANDOFF_KEPT`, and `ds2 handoff check` runs with no key finding caused by the schema version

### Requirement: Acts travel with the change
`ds2 handoff export` SHALL copy a change's `parity/acts.json` to the target byte for byte with the rest of the change and record its sha256 in the export's file baseline. In the target the file SHALL be the operator's to edit: an edit SHALL NOT change the classification `ds2 handoff check` gives any key, and a later export SHALL NOT rewrite it.

#### Scenario: The exported copy equals the run's
- **WHEN** `ds2 handoff export <run> --into <target>` exports a change whose `parity/acts.json` holds three acts
- **THEN** the target's copy has the run copy's sha256 and `handoff.json` lists `parity/acts.json` among that export's files

#### Scenario: An edited act changes no classification
- **WHEN** RULE-018's act is edited in the target's `parity/acts.json` and nothing else changes
- **THEN** `ds2 handoff check <target>` still reports RULE-018 `untouched`

### Requirement: A handed-off run's current act is the target's
For a handed-off run, the act a key's evidence is compared with SHALL be the entry in the target port change's `parity/acts.json`; for any other run it SHALL be the entry in `analysis/acts.json`.

#### Scenario: Editing the target's act makes its evidence stale
- **WHEN** RULE-018 has current `legacy` evidence and its act is then edited in the target's `parity/acts.json`
- **THEN** `ds2 acts status <target>` reports `W_EVIDENCE_STALE [RULE-018]`

### Requirement: Guidance names drafted acts
The apply guidance handoff writes into the target's config SHALL include one entry saying that a key with a drafted act in the change's `parity/acts.json` needs no action in `act.py`, that a key listed in `OVERRIDES` is acted by hand, and that a wrong drafted act is corrected in `parity/acts.json`. The entry SHALL be appended under the existing rule; entries already in a target SHALL be kept as they are.

#### Scenario: An existing target gains the entry
- **WHEN** `ds2 handoff export <run> --into <target>` runs into a target whose config already holds the earlier guidance entries
- **THEN** the config's apply guidance holds the earlier entries unchanged and the drafted-acts entry once

### Requirement: Guidance names the legacy check
The apply guidance SHALL include one entry saying: for a change with drafted acts, before implementing a key, run the harness on the change with `--legacy-only` and record it with `ds2 acts record --stdin .`; on `contradicts`, do not implement to the rule, and correct the acceptance entry and the requirement or record a `not-sure` disposition; on `broken` or `missed`, correct the act first. It SHALL be appended under the existing rule.

#### Scenario: A fresh target carries the entry
- **WHEN** `ds2 handoff export <run> --into <target>` runs into a directory with no `openspec/`
- **THEN** the target config's apply guidance holds one entry naming `--legacy-only`, `ds2 acts record --stdin .`, `contradicts` and `not-sure`
