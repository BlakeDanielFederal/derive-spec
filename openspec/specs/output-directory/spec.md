# output-directory Specification

## Purpose

Lets a project choose where derive-spec's deliverables (the rendered OpenSpec tree and generated reports) are rooted via `derive-spec.yaml`, so a legacy repo can accumulate extracted specs under its own `docs/` without a separate rewrite-target repo.

## Requirements

### Requirement: Configurable output directory
The project SHALL accept an `output_dir` key in `derive-spec.yaml` naming the directory under
which rendered OpenSpec artifacts and generated reports are rooted. A relative value MUST
resolve against the workspace root; an absolute or `~`-anchored value MUST resolve as given.
When `output_dir` is unset, all output paths MUST be exactly what they were before this key
existed.

#### Scenario: Relative path anchors to workspace root
- **WHEN** `derive-spec.yaml` contains `output_dir: docs`
- **THEN** rendered changes are written under `<workspace>/docs/openspec/changes/`

#### Scenario: Unset keeps legacy paths
- **WHEN** `derive-spec.yaml` has no `output_dir` key
- **THEN** `render` writes OpenSpec artifacts under the workspace root exactly as before

### Requirement: Output path resolution precedence
Commands that write deliverables MUST resolve the output root from an explicit flag when one
is offered, else `output_dir` from `derive-spec.yaml`, else the previous default. `configure`
SHALL accept `--output-dir` to set the key while preserving unrelated existing keys.

#### Scenario: Flag wins over yaml
- **WHEN** `output_dir: docs` is configured and `render --output-dir /tmp/out` runs
- **THEN** the render writes under `/tmp/out/openspec/` and the yaml is unchanged

#### Scenario: Configure sets only output_dir
- **WHEN** `configure --output-dir docs` runs in a workspace whose yaml sets `source_root`
- **THEN** the yaml afterwards sets both `source_root` (unchanged) and `output_dir: docs`

### Requirement: Output directory validation
A value that does not name an existing directory or cannot be created MUST be rejected as a
usage error (exit code 2, config-style error message), never a crash and never a silently
ignored path. The same validation SHALL apply whether the value arrives by flag or by yaml.

#### Scenario: Missing un-creatable parent
- **WHEN** `output_dir` names a path whose parent does not exist and cannot be created
- **THEN** the command exits 2 with a message naming the bad path

### Requirement: Gate validates the relocated tree
When `--gate` runs after a render into a configured `output_dir`, the OpenSpec validation
MUST run against the rendered tree at that output root, and MUST still fail when zero items
were validated.

#### Scenario: Gate applies under docs
- **WHEN** `output_dir: docs` is configured and `render --mode change --gate` renders two changes
- **THEN** validation runs against `docs/openspec/changes/derive-*` and reports their result

### Requirement: Internal state never relocates
Ledger, bundles, index, assignments, log and proposal stores MUST remain under
`.derive-spec/` regardless of `output_dir`; only deliverable artifacts follow the key.

#### Scenario: Ledger stays in the workspace state dir
- **WHEN** `output_dir: docs` is configured and statements have been submitted
- **THEN** `.derive-spec/statements/` and the ledger still live at their existing paths