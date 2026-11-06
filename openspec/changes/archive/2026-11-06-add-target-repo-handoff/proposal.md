# Proposal

## Why

A finished ds2 run ends in an openspec workspace inside the run directory: initialized with
`--tools none`, on the stock `spec-driven` schema, with a config whose `parity:` block
openspec's parser silently drops. The port itself happens somewhere else — the modern
target repo, where an agent runs `/opsx:apply` — and nothing carries the run's artifacts
there: no skills, no target-stack context, no apply or archive guidance naming the harness
and the parity bar, acceptance files openspec does not track, and an implementation index it
never reads. Every port starts with hand-copying and re-explaining what the run already
knows. Separately, the parity-harness spec and the generated `parity:` guidance both name
`ds2 parity record --stdin`, and the disposition-packets spec names `ds2 packet ingest
--stdin`, but both commands reject `--stdin` as an unknown option.

## What Changes

- **`ds2 handoff <run> --into <target>`** (new capability `target-handoff`): exports a
  finished, parity-prepared run into an existing target directory. It runs `openspec init`
  there when the target has no `openspec/` (tools default from the run's runner type,
  profile pinned to `core`), writes the port context and apply/archive operations guidance
  into the target's `openspec/config.yaml` without overwriting edited values, installs the
  bundled `legacy-port` schema, copies every gate-passed change with its `.openspec.yaml`
  pinned to `legacy-port` and its acceptance banner re-stamped as editable evidence, exports
  `INDEX.md`, the target architecture document, and the parity harness with its adapters
  (write-once), then gates on `openspec schema validate legacy-port` and a strict validate of
  every exported change. (D1, D2, D6, D8, D10, D11, D12)
- **A link between run and target** (`target-handoff`): `<run>/.derive-spec/handoff.json`
  records the target, run id, exported change ids, schema and openspec versions, tools, and
  a baseline hash per exported file; a gitignored `<target>/.derive-spec/run.json` records
  the run path and the legacy source root. Committed target files carry no machine-local
  path. (D7)
- **Per-change freeze** (`target-handoff`, modified `parity-harness`): exported changes are
  frozen in the run — `ds2 propose` refuses to redraft an exported group with
  `E_HANDOFF_FROZEN`, and `ds2 parity prepare` leaves exported change directories untouched.
  A later handoff exports only new change ids and replaces `INDEX.md` or the schema only
  when the target copy is unedited. (D9)
- **The `legacy-port` schema** (new capability `legacy-port-schema`): spec-driven's four
  artifacts plus a `parity` artifact that generates `tests/acceptance.md` as the legacy
  evidence; apply requires tasks and parity, and its instruction runs the harness and records
  verdicts. Requirement names carry their evidence key; the authoring convention is that the
  acceptance entry says what legacy does and the spec says what the new system shall do, so a
  deviation needs a recorded `change` disposition. Port rules live in the schema, not in the
  target's global `rules:` map, so `spec-driven` changes for target-only work never see
  them. (D3, D4, D5)
- **Parity commands accept a target** (modified `parity-harness`): `ds2 parity status` and
  `ds2 parity record` given a handed-off target act on its linked run; `ds2 parity record`
  and `ds2 packet ingest` accept the `--stdin` flag their specs already name. (D7)
- New findings: `E_HANDOFF_TARGET`, `E_HANDOFF_UNPREPARED`, `E_HANDOFF_FROZEN`,
  `E_OPENSPEC_VERSION`, `W_HANDOFF_UNEXPORTED`, `W_HANDOFF_KEPT`.

**Out of scope:**
- Reconciling the target with the run: classifying edits (corrections, deviations,
  refutations, added rules), hashing scenarios onto verdicts, reading target acceptance files
  as the parity source, a one-shot disposition command, and the tracker following the link —
  all belong to the follow-up change `add-handoff-reconciliation`.
- Multi-repo targets and openspec stores; sharing a port across people or machines (records
  stay in the run directory).
- Creating, git-initializing, or committing in the target repo; scaffolding target code.
- Changing the propose stage: it keeps drafting under `spec-driven`, and its prompts and
  journal hashes are unchanged.
- Executing the harness — the project's runtime still runs it.

## Capabilities

### New Capabilities

- `target-handoff`: the `ds2 handoff` command — readiness and target refusals, target
  initialization, the target config, write-once exports of changes, index, architecture
  document, and harness, the run-to-target link, the per-change freeze, the version floor,
  the validation gate, and the command's JSON payload and exit codes.
- `legacy-port-schema`: the bundled openspec workflow for port changes — its artifact graph,
  the acceptance artifact as legacy evidence, the evidence-key naming convention, the
  evidence-versus-contract authoring convention, the apply instruction, and the separation of
  port rules from the target's global rules.

### Modified Capabilities

- `parity-harness`: prepare leaves handed-off change directories untouched; `parity status`
  and `parity record` resolve a handed-off target to its linked run.

## Impact

- New handoff module and bundled schema package data; a `handoff` command in the CLI; the
  openspec driver gains init with tools and profile, a version probe, and schema validation;
  parity's run loading resolves a target pointer and prepare skips exported changes; the
  propose stage checks the freeze; six new findings codes.
- Tests: a stub-driven handoff suite in the default run (no network, openspec calls faked);
  an `openspec`-marked end-to-end that hands the tiny-cobol fixture run into a temporary
  target and runs the real `openspec status`, `schema validate`, and strict validate there.
- Docs: `docs/architecture.md` gains the handoff flow; CLAUDE.md's module map gains the
  handoff module.
- No new dependency. Handoff needs openspec 1.15.0 or newer; no other command's requirement
  changes.
