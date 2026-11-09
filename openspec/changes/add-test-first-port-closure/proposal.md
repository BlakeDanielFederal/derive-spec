# Proposal

## Why

A port change in the target repo closes today on one kind of evidence: the parity
harness's verdicts, recorded through `ds2 parity record` and counted by
`ds2 parity status`. That is black-box evidence across both systems. Nothing in the
`legacy-port` schema or in ds2's drafts asks the implementer to write the target's own
tests first, or ties those tests to the spec's scenarios — `tasks.md` says "verify with
tests for scenario X" per task, but nothing orders the tests ahead of the code, names
them, or checks that every scenario got one. An agent working a port change can
implement, tick tasks, run the harness, and never write a test the target keeps.

The code pointers that make a port reviewable are also weaker than they look. Each
acceptance entry cites one `path:start-end` range into the legacy source, relative to
`legacyRoot` in `.derive-spec/run.json`. Line ranges rot the moment the legacy repo
moves; a rule's other sightings (`alsoCited`) never reach the target; and when the
harness reports a failed verdict, the implementer has to look the citation up by hand.

OpenSpec can only gate on a file's existence (its schema reference says so, and the
community `anvil` schema says the same of its TDD gate: "enforce the gate with your own
CI or hook"). ds2 already owns the one mechanical gate a port has — `ds2 parity status .`
— so it is the right place to make tests count.

## What Changes

- The bundled `legacy-port` schema becomes **version 2** with two new artifacts:
  - `test-plan` → `tests/test-plan.md`, requiring `specs` and `parity`, added to
    `apply.requires`: one row per spec scenario of every keyed requirement — key,
    requirement, scenario, test file, test name, state (`red` / `green` / `n/a`),
    and the proof command that passed. Apply is not ready until the file exists.
  - `verify` → `tests/verify.md`, requiring `tasks` and `test-plan`, written after
    apply: runs the harness, records its output through `ds2 parity record`, audits
    the ledger against `ds2 parity status . --json`, records the full test-suite
    command and result, and ends with a machine-readable `DECISION:` line.
  - The apply instruction becomes per key: read the cited range (and anchor) → write
    the row's named test and see it red → implement → green with its proof command →
    harness row. Archive guidance requires `ds2 parity status .` to report no missing
    verdict **and** no open test-plan row.
- `ds2 parity prepare` (run and target) pre-writes `tests/test-plan.md` skeleton rows
  deterministically from the spec's `#### Scenario:` headings — zero runner calls —
  and on later prepares merges: filled rows are kept by (key, scenario), new scenarios
  are appended red, rows whose scenario vanished are kept and flagged.
- `ds2 parity status` reads the ledger beside the verdicts: a row counts only when its
  state is `green` (or `n/a`) **and** it names a proof command; it reports rows missing,
  red, unproven and orphaned (`W_TESTPLAN_OPEN`, `W_TESTPLAN_ORPHAN`), and a change is
  `closed` only when both missing verdicts and open rows are zero. ds2 still runs no
  target code: the ledger is self-reported, the proof command makes it auditable.
- Pointer hardening, all zero-call: the legacy repo's git commit is recorded at run
  start (`sourceSnapshot.commit`, with a dirty flag) and written to `run.json` as
  `legacyCommit`; `handoff check`'s citation check falls back to that commit when the
  working tree has moved; acceptance entries and `scenarios.json` carry `alsoCited`
  ranges and an `Anchor:`; the harness prints a failed verdict's citation and anchor.
  The scenario hash is unchanged, so no recorded verdict goes stale.
- Drafting changes (call hashes change — new runs only; finished stages never re-run):
  the extractor returns an `anchor` (enclosing function / method / class) per rule and
  the referee may correct it; `artifact_tasks.md` and `DEFAULT_RULES["tasks"]` make
  every drafted `tasks.md` test-first per key, naming `tests/test-plan.md`.
- The schema's three unchanged templates and shared instruction text are re-diffed
  against upstream `spec-driven` (1.16.1): one added line about scenario WHEN/THEN
  steps is ported.
- README (legacy-port section, parity section, handoff tables), docs, `test_prompts.py`
  hash pins, `SHIPPED_DIGESTS`.

Out of scope: a `design.md` "legacy mechanics" section (declined); an adversarial
review artifact; the tracker's `verified` rung (stays verdict-based; a follow-up may
add the ledger); re-deriving the Flask run or touching the Go target; `operations.verify`
in the target config — openspec 1.16.1 accepts only `apply` and `archive` operation
ids (`OPERATION_IDS` in `project-config.ts`), which is why verification is an artifact.

Design decisions D1–D14 in design.md.

## Capabilities

### New Capabilities
- `test-plan-ledger`: the test-first ledger — `tests/test-plan.md` rows generated from
  spec scenarios, merged on re-prepare, counted toward closure with a proof command,
  never executed by ds2.

### Modified Capabilities
- `legacy-port-schema`: version 2 — `test-plan` and `verify` artifacts, `apply.requires`
  gains `test-plan`, the per-key test-first apply instruction, the acceptance entry's
  optional `Anchor:` and `Also cited:` lines, the upstream scenario-step line.
- `parity-harness`: prepare writes/merges the ledger (run and target); status reports
  ledger rows and `closed`; scenarios carry `anchor` and `alsoCited` outside the hash;
  the harness prints citation and anchor on a failed verdict (new digests).
- `target-handoff`: archive guidance names the ledger; apply guidance names the
  test-first order; `run.json` carries `legacyCommit`; the exported ledger is write-once.
- `handoff-reconciliation`: citation ranges resolve against `legacyCommit` when the
  working tree no longer has the file or lines; `Also cited:` ranges are checked too.
- `rule-extraction`: rule cards carry an `anchor`, verified by the referee; the
  run-start snapshot records the legacy commit.
- `change-drafting`: drafted `tasks.md` is test-first per key and names the ledger.

## Impact

- `src/derive_spec_v2/handoff/schemas/legacy-port/` (schema.yaml v2, two new templates,
  acceptance template), `parity/__init__.py` (prepare, prepare_target, parity_status,
  new ledger module), `parity/templates.py` (harness stderr line; `SHIPPED_DIGESTS`),
  `handoff/__init__.py` (guidance text, `_write_pointer`), `models/handoff.py`
  (`RunPointer.legacyCommit`), `models/state.py` (`SourceSnapshot.commit`/`dirty`),
  `models/rules.py` (`RuleCard.anchor`, `RefereeVerdict.correctedAnchor`),
  `reconcile.py` (entry reader, `unresolved_ranges`, `catalog_scenario`),
  `extract/catalog.py` + `extract/render.py` (anchor), `prompts/extract_*.md`,
  `referee.md`, `artifact_tasks.md`, `propose/openspec_cli.py` (`DEFAULT_RULES`),
  `findings.py` (`W_TESTPLAN_OPEN`, `W_TESTPLAN_ORPHAN`, `E_TESTPLAN`), `cli.py`
  (status payload), README, docs.
- Compatibility: every prompt change re-keys the affected calls for runs that have not
  finished that stage; finished stages never re-run. Existing acceptance entries and
  ledgers in targets are never overwritten. Untouched target schema copies upgrade on
  the next export; an edited copy is kept (`W_HANDOFF_KEPT`), so a target on v1 keeps
  working — its changes simply have no `test-plan`, and `parity status` reports the
  rows missing. Recorded verdicts stay current (hash unchanged).
- Tests: `test_legacy_port_schema.py`, `test_parity*.py`, `test_handoff*.py`,
  `test_reconcile.py`, `test_prompts.py` (pins), `test_extract*.py`; one
  `-m openspec` check that `openspec schema validate legacy-port` passes at v2.
