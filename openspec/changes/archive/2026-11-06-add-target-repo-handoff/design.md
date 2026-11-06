# Design

## Context

Stage C drives openspec as a deterministic subprocess: `init <out> --tools none`, a
`config.yaml` patched with ds2's context and per-artifact rules, `new change`, the artifact
DAG from `status --json`, and `validate --strict` as the gate. The runner only ever drafts
artifact content, and ds2 embeds openspec's per-artifact instruction text verbatim in its
drafting prompts, so the instruction text is part of every propose call hash. `parity
prepare` then adds, per gate-passed change, `parity/scenarios.json`, `parity/seed.sql`, and
`tests/acceptance.md` (all rebuilt from the catalog), the workspace `INDEX.md`, a write-once
harness with adapters under `<run>/.derive-spec/parity/`, and a `parity:` key in the
workspace config that openspec's config parser drops without a warning.

openspec 1.15.0 offers what the target needs: project schemas under `openspec/schemas/`
(validated by `openspec schema validate`), per-change schema selection (a change's
`.openspec.yaml` outranks the config default, and the config's `rules:` map is checked
against every schema in the project), a `context` injected into every artifact and into
apply/archive instructions, `operations.apply.guidance` / `operations.archive.guidance`, and
`init --tools <ids> --profile core`. A probe run of `openspec init --tools claude --profile
core --no-animation --no-copilot-cloud` writes `openspec/{specs,changes/archive}`, six
`.claude/skills/openspec-*` skills, and a `config.yaml` holding only `schema: spec-driven`
plus commented examples. Skill files are openspec-owned: `openspec update` regenerates them.

The operator works alone on one machine; run directories are gitignored and never pushed;
derived specs are fixed in place in the target before they are applied.

## Goals / Non-Goals

**Goals:**
- One command turns a finished, prepared run into a target repo an agent can apply from
- All port-specific steering lives where it survives `openspec update`: the schema and the config
- Target-only work stays on plain `spec-driven`, free of port rules
- The run stays the system of record (catalog, dispositions, parity verdicts) and is linked, not copied
- Nothing an operator edited in the target is ever overwritten
- Existing runs hand off as they are: no re-run, no journal re-pricing

**Non-Goals:**
- Reconciling target edits with the run (follow-up change `add-handoff-reconciliation`)
- Stores, multiple target repos, multiple machines
- Creating or committing in the target repo, or scaffolding target code
- Changing what the propose stage drafts or how

## Decisions

**D1 — Export into the target and freeze the run copy.** `ds2 handoff` copies each
gate-passed change into `<target>/openspec/changes/`, and from then on the target copy is the
working copy. The run copy stays as the record of what ds2 handed over: the baseline for
reconciliation, unchanged. Alternatives: (a) the run directory becomes the target repo.
Rejected — ds2's resumable state, analysis files, and journal would share a repo with
product code. (b) Propose writes straight into the target's `openspec/`. Rejected — a
multi-call, resumable, repair-looping stage would write into a repo the operator is editing,
and there would be no untouched baseline to compare against. (c) The run's `openspec/`
becomes an openspec store the target points at. Rejected — specs would live outside the code
repo (in a gitignored run directory), every task tick and archive would write outside the
agent's working directory, and stores are beta.

**D2 — Propose stays on `spec-driven`; handoff pins `legacy-port`.** Handoff writes each
exported copy's `.openspec.yaml` with `schema: legacy-port` (keeping `created`). Since a
change's metadata outranks the project default, the copies run under the port schema while
the run copies keep `spec-driven`. Alternative: create changes under `legacy-port` during
propose. Rejected — the schema's instruction text would enter every drafting prompt, so every
propose call hash would change and resumed runs would pay for their calls again; the propose
loop would need a path for the new `parity` artifact; and every existing run would need
re-proposing before it could hand off.

**D3 — Two schemas; port rules live in the port schema.** The target config defaults to
`spec-driven`. Exported changes carry `legacy-port`, and an operator opts a hand-written
change in with `openspec new change <name> --schema legacy-port`. The port's authoring rules
(evidence keys, the evidence/contract split, citations) are written into `legacy-port`'s
instructions and templates; the target config's `rules:` map gets nothing. Alternatives:
(a) one `legacy-port` schema as the target default. Rejected — target-only work (CI,
observability, provider swaps) would have to fill legacy-evidence sections, which invites
fabricated citations, adds ceremony with no optional-artifact escape, and outlives the port.
(b) Port rules in the global `rules:` map. Rejected — the map is keyed by artifact id across
all schemas, so `proposal` rules would leak into every `spec-driven` proposal. The run's own
workspace config is unchanged: its rules still steer ds2's drafting.

**D4 — The `legacy-port` graph.** proposal → specs → design → tasks as in spec-driven
(instructions forked from openspec 1.15.0's `spec-driven`), plus `parity` generating
`tests/acceptance.md`, requiring `specs`; apply requires `tasks` and `parity` and tracks
`tasks.md`. Acceptance entries are evidence about legacy, independent of the task breakdown,
so tasks do not wait on them; apply needs both. Alternatives: (a) `tasks` requires `parity`.
Rejected — it orders authoring for no benefit and, for derived changes, would claim a
dependency the drafts never had. (b) Make `parity/scenarios.json` the artifact. Rejected —
agents write structured markdown more reliably than JSON, and the markdown is what a reviewer
reads; the JSON stays a derived file.

**D5 — Acceptance is evidence; the spec is the contract.** The schema text sets the
authoring convention: an acceptance entry records what the legacy system does (Given / When /
Then / Edge cases / Citation); a requirement records what the new system shall do, named with
its evidence key in parentheses (`RULE-NNN`, or `<change-id>/h<N>` for a hand-added
behavior). Correcting a misread legacy behavior edits both; a deviation edits only the
requirement and needs a recorded `change` disposition. This change ships the convention;
`add-handoff-reconciliation` detects which edits happened. Alternative: edit only the spec and
declare intent with a new `correct` disposition. Rejected — a correction still has to change
what parity expects, which lives in the acceptance entry, so it never saves an edit and adds
vocabulary.

**D6 — Tools follow the runner; profile is pinned.** `--tools` defaults to the openspec tool
matching the run's runner type (`claude` → `claude`, `codex` → `codex`, `gemini` → `gemini`,
`copilot` → `github-copilot`, `custom` → `none`), and init always passes `--profile core
--no-animation --no-copilot-cloud`. Alternatives: (a) `--profile custom`. Rejected — it reads
the machine's global workflow selection, so two exports of the same run could ship different
skills. (b) `--tools all`. Rejected — dozens of tool directories nobody uses.

**D7 — The link: a run record plus a gitignored pointer.** `<run>/.derive-spec/handoff.json`
holds the target path, run id, exported change ids, schema name and version, openspec
version, tools, time, and a sha256 per exported file (the baseline). `<target>/.derive-spec/
run.json` holds the run path, run id, and legacy source root, and handoff adds it to the
target's `.gitignore`. Agents read the legacy root from that file (the context says where);
`ds2 parity status|record <target>` resolves the run through it. Run identity is the run id:
a pointer with the same run id at a moved path is refreshed, and a different run id is
`E_HANDOFF_TARGET`. `ds2 parity record` and `ds2 packet ingest` also accept `--stdin`, the
form their specs and the generated guidance already use (stdin stays their only input). Alternatives: (a) absolute paths
in the target's `config.yaml` context. Rejected — that file is committed, so the paths go
stale or leak if the repo is ever pushed. (b) A ds2-only key in `config.yaml`. Rejected —
still committed, and openspec drops unknown keys, so agents could not see it anyway.

**D8 — The harness moves to the target, write-once.** Harness and adapters are copied to
`<target>/.derive-spec/parity/` at the same relative paths, so the run command in the
guidance is identical in both places. Filled-in adapters are target-stack code and belong in
the target's history; only `run.json` is gitignored. Alternative: leave the harness in the
run. Rejected — an agent would run scripts outside its repo (a permission prompt per run),
and adapter code would live in an unversioned directory.

**D9 — Freeze per change; replace only what is unedited.** Exported change directories are
never overwritten in the target, and never rewritten in the run: `parity prepare` skips them
(listed as kept), and `--force` on any stage command over a handed-off run is refused with
`E_HANDOFF_FROZEN`. `--resume` is unaffected (gate-passed changes are already skipped).
Changes not exported (gate-failed) stay workable, and a later handoff exports them.
`INDEX.md` and the installed schema files are replaced only when their target sha256 still
matches the last export, and kept with `W_HANDOFF_KEPT` otherwise. Alternatives:
(a) re-export overwrites. Rejected — it would erase the in-place fixes the operator makes.
(b) `--force` allowed with a warning. Rejected — a forced restart reassigns rule ids and
silently invalidates the baseline the follow-up change compares against; re-deriving is a new
run in a new output directory.

**D10 — A version floor of 1.15.0.** Handoff probes `openspec --version` and refuses older
versions with `E_OPENSPEC_VERSION`. 1.15.0 is the version the bundled schema, operations
guidance, and per-change schema resolution were checked against; the version used is
recorded in `handoff.json`. Alternative: no check. Rejected — an older CLI could reject or
drop the `operations` block and leave the agent without the parity loop, with nothing
reporting it.

**D11 — openspec gates the export.** After writing, handoff runs `openspec schema validate
legacy-port` and `openspec validate <change> --strict` in the target for the changes it just
exported; failures are `E_GATE_FAILED` (exit 1) with the files kept. Alternative: trust the
run's gate. Rejected — the run validated under `spec-driven`, and the copy runs under a
different schema with a different CLI working directory.

**D12 — Config writes are additive.** When the target has no `openspec/`, init creates it;
handoff then sets `schema`, `context`, and the two `operations` guidance lists only where
absent, appending its block textually so init's comments survive, and appends guidance
entries without duplicates. A key with a value is kept (`W_HANDOFF_KEPT`). The context
references `openspec/target-architecture.md` instead of inlining it, keeping well under
openspec's 50 KB context limit. Alternative: regenerate the config on each handoff.
Rejected — the operator will tune the context as the port proceeds.

## Compatibility

- Additive. Runs without `handoff.json` behave exactly as before; no command other than
  `handoff` touches a target.
- Existing finished runs (for example `flask-realworld`) hand off as they are: no re-run, no
  new runner call, no journal change. Their `.openspec.yaml` files in the run stay
  `spec-driven`.
- Propose prompts and call hashes are unchanged (D2).
- The run workspace's `parity:` config key is unchanged; its `ds2 parity record --stdin`
  text becomes a command that works.
- `--force` over a handed-off run changes from "discard and restart" to a refusal; runs that
  were never handed off keep the old behavior.

## Risks / Trade-offs

- [The forked instructions drift from openspec's own `spec-driven` as upstream improves it]
  → the schema carries a version; the `openspec`-marked e2e validates it against the
  installed CLI; re-forking is a deliberate schema version bump.
- [Run directory moved or deleted after handoff] → `ds2 parity` commands report the dangling
  pointer with `E_CONFIG`; a handoff from the moved run (same run id) refreshes the pointer.
- [Custom-runner runs export no skills (`--tools none`)] → the payload says so, and `--tools`
  sets them explicitly.
- [The default tool's directory, for example `.claude/`, lands in a repo that ignores it] →
  init's choice, not ds2's; handoff does not edit the target's ignore rules beyond
  `.derive-spec/run.json`.
- [Guidance is advisory: openspec only checks that artifacts exist] → closure is still
  enforced by `ds2 parity status`; the guidance only points the agent at it.

## Migration Plan

None required. Hand off any finished run once `ds2 parity prepare` has run over it.
Rollback: delete the target's copied `openspec/` entries and `.derive-spec/`, then
`<run>/.derive-spec/handoff.json`, which unfreezes the run.

## Open Questions

- Whether `ds2 run` should later gain `--handoff <target>` to compose prepare and handoff
  into one invocation. Deferrable: it changes nothing in this contract.
