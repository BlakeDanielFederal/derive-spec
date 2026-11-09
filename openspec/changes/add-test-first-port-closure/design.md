# Design

## Context

- `legacy-port` v1 lives in `handoff/schemas/legacy-port/` (schema.yaml + five
  templates), forked from openspec 1.15.0's `spec-driven`. Handoff installs it with
  `install_schema` (replace while every file matches the record's hashes). Upstream
  `spec-driven` has drifted by exactly one line since 1.15.0 (openspec 1.16.1: every
  scenario needs a WHEN/GIVEN step and a THEN step).
- OpenSpec gates on file existence only. `operations` in `config.yaml` accepts only
  `apply` and `archive` (`OPERATION_IDS` in `src/core/project-config.ts`; an unknown
  id warns and is dropped). `rules` reach artifact creation only; `verify` receives none.
- `parity_status` (parity/__init__.py) computes coverage from `ParitySet.scenarios` and
  the latest verdicts; its payload is `{changes: [{change, bootstrap, rules, covered,
  missing, stale}], next, missing}`. `prepare` writes scenarios/seed/acceptance per
  change and skips handed-off ones; `prepare_target` rewrites only `scenarios.json`
  and a placeholder seed for active port changes.
- `reconcile.catalog_scenario` and `Entry.hash` compute `scenario_hash(given, when,
  then, edge, citation)`; `read_entries` reads the five labelled lines and ends a block
  at a heading or `---`. `read_requirements` keeps each requirement's normalized block
  text through its scenarios but does not list scenarios separately.
- `RuleCard` has `source` and `alsoCited`; `RefereeVerdict` has `correctedSource`.
  `SourceSnapshot` has `files`, `loc`, `manifestSha`, `legacyManifestSha`.
  `RunPointer` has `runId`, `run`, `legacyRoot`.
- Every prompt template's rendering and the extractor call key are pinned in
  `tests/test_prompts.py`; the harness texts are pinned in `SHIPPED_DIGESTS`.
- The real Go target holds nine v1 port changes with filled acceptance files and a
  pre-fix harness; it must keep working untouched.

## Goals / Non-Goals

**Goals:**
- A port change is closed only when the target's own tests (ledger) and the parity
  harness (verdicts) both say so, with ds2 as the mechanical gate.
- Every ledger row and acceptance entry points the implementer at the legacy code in a
  way that survives the legacy repo moving.
- No recorded verdict goes stale; no finished stage re-runs; no target file an
  implementer filled is ever overwritten.

**Non-Goals:**
- ds2 executing tests, the harness, or any target program.
- Changing the tracker's `verified` rung.
- A review artifact; a design.md legacy-mechanics section; `operations.verify`.
- Re-deriving the Flask estate or exporting into the Go target.

## Decisions

User-confirmed 2026-11-08 (after the proposal was drafted): D3 verify artifact over
archive-guidance-only or both; D5 `green`/`n/a` plus a proof command over state-only or a
known-runner allowlist; D7 keep-and-warn orphans over fuzzy re-pairing or dropping; D10
hash unchanged over including anchor/alsoCited. Earlier (explore session): D1, D2, D9,
D11, D12, D14.

**D1 — Evolve `legacy-port` to version 2; no second schema.**
Chosen over forking a new `legacy-port-tdd`: one convention for `handoff check`,
`prepare <target>` and the tracker; untouched target copies upgrade on the next export
through the existing hash rule, edited copies stay (`W_HANDOFF_KEPT`). `version: 2`
is informational to openspec (the reference says the value changes no behavior) but
lets `ds2 parity status` and tests tell the copies apart.

**D2 — `test-plan` is an artifact in `apply.requires`, not a tasks.md convention.**
File existence is the only gate openspec enforces, so the ledger must be a file apply
waits for. Requires `[specs, parity]`: rows derive from the spec's scenarios and the
keys must already have evidence. Rejected: a `## Tests` section in tasks.md (nothing
could gate on it; tasks are ticked, not proven).

**D3 — Verification is a `verify` artifact, not `operations.verify` guidance.**
openspec 1.16.1 rejects `operations.verify` (D-context). The `anvil` community schema
uses a post-apply `verify` artifact with a machine-readable `DECISION:` line; we adopt
that shape at `tests/verify.md`, `requires: [tasks, test-plan]`, outside
`apply.requires`. ds2 does not read it: the enforceable facts (verdicts, rows) are
already in `ds2 parity status`. Rejected: putting the audit into archive guidance only
(no record of the suite run survives).

**D4 — Ledger shape: a markdown table, seven columns, three states.**
`| Key | Requirement | Scenario | Test file | Test name | State | Proof |`. States are
`red`, `green`, `n/a` (a scenario proven by a mechanical check — the `anvil` precedent;
Proof names the check). Rows are identified by (Key, Scenario). ds2 owns the banner,
header, Key, Requirement and Scenario cells; everything else is the implementer's.
A multi-key requirement `(RULE-017, RULE-039)` yields one row per key per scenario so
closure is per key, matching the parity set. Rejected: JSON or YAML (the implementer
edits this file by hand, beside tasks.md); a per-row id column (the pair is enough and
survives renumbering).

**D5 — A row counts only as `green`/`n/a` **with** a Proof command.**
The user's call ("ledger + proof command"). ds2 never runs it (the project's runtime
owns execution, as with the harness); the proof makes the self-report auditable and is
what `verify` re-runs. An open row = `red`, a `green`/`n/a` with empty Proof, a generated
row never filled, or a keyed requirement with no row. Orphaned rows (scenario gone)
never count either way and warn `W_TESTPLAN_ORPHAN`.

**D6 — Status gains per-change `tests` counts and `closed`; `missing` and `next` are unchanged.**
Payload: `tests: {rows, proven, red, unproven, orphaned, keysWithoutRows}` and
`closed: bool` per change. `W_TESTPLAN_OPEN` (warning, exit 1) names open rows' keys.
`E_TESTPLAN` (exit 2) for an unparseable ledger — status refuses to guess and prepare
keeps the file byte-identical, the same posture as an unreadable store (D15 of change
7). Existing consumers (tracker, verify skill) keep reading `missing`.

**D7 — Prepare generates and merges the ledger from the spec files, run and target.**
Rows come from `read_requirements` extended to list each block's `#### Scenario:`
headings (a new `Requirement.scenarios: tuple[str, ...]`), over `specs/**/*.md` of the
change directory — the run's own specs before handoff, the target's after. Merge on
re-prepare: keep a row by (Key, Scenario); append new scenarios red; keep filled rows
whose scenario vanished, marked orphaned (a new `Orphaned` note in the Scenario cell is
rejected — it would change the identity; instead a trailing `<!-- orphaned -->` comment
on the row, which the parser strips). A generated row is one with empty Test file, Test
name, Proof and State `red`; such rows may be dropped when their scenario vanishes.
Rejected: regenerating the whole file (loses the implementer's cells); write-once like
seed.sql (new scenarios would never get rows).

**D8 — Handed-off changes keep their ledger frozen in the run; the target copy is live.**
Same rule as acceptance.md: `prepare <run>` skips handed-off changes; `handoff export`
copies the ledger once and never overwrites it (`export_change`'s staging + presence
check); `prepare <target>` merges it. A target change with no ledger (exported under v1)
gets one from `prepare <target>`; until then status reports its keys as having no row.

**D9 — Record the legacy commit at run start; resolve citations against it as a fallback.**
`SourceSnapshot.commit` and `.dirty` from `git -C <src> rev-parse HEAD` / `git status
--porcelain` at `_prepare` (new runs only; existing snapshots are never re-recorded,
D29). `RunPointer.legacyCommit` is written by `_write_pointer`. `reconcile.unresolved_
ranges(…, root, commit="")` tries the working tree, then `git -C root show
<commit>:<path>` for the line count; a range resolved only at the commit is `resolved`
and the `PortChange` key result records `resolvedAt: "commit"`. No `git` or no commit:
working tree only, as today. Rejected: `git blame`-style line tracking (over-reach);
storing the commit in acceptance files (machine-local data stays in run.json, per the
target-handoff requirement).

**D10 — Anchor and alsoCited ride along; the scenario hash is unchanged.**
`catalog_scenario` adds `anchor` and `alsoCited`; `Entry` gains `anchor` and
`also_cited`; `read_entries` accepts optional `Anchor:` and `Also cited:` lines after
`Citation:`. `scenario_hash`'s five inputs do not change, so every recorded verdict stays
current (the parity-harness delta tests this). Acceptance payload writes `Anchor:` and
`Also cited:` only when non-empty; the template shows both. Rejected: folding the anchor
into the citation string (`path:start-end#symbol` would break `CITATION_RE` consumers).

**D11 — Anchor comes from the extractor; the referee may correct it.**
`extract_module.md` / `extract_lens.md` ask for `anchor` (optional; empty at module
level); `RuleCard.anchor: str = ""`; `referee.md` shows it in the fenced card and
`RefereeVerdict.correctedAnchor` replaces it on `confirmed`/`wrong-citation`. Rendered
as an `Anchor:` line in BUSINESS_RULES.md (`block()`-escaped) and `anchor:` in the
drafting `RULE` fence after `citation:`. Validation: optional field, so an old reply
shape needs no repair. All five prompts' pins in `test_prompts.py` change; extract
calls re-key for runs mid-extract only. Rejected: deriving the symbol mechanically
(no language-neutral way across COBOL, Python, Go, Java).

**D12 — Drafted tasks become test-first through the prompt and `DEFAULT_RULES`.**
`artifact_tasks.md` gains a "per key: tests red → implement → green + proof → harness
row" structure and names `tests/test-plan.md`; `DEFAULT_RULES["tasks"]` gains the same
rule in one line, so the workspace config and the prompt agree. Finished propose stages
never re-run; a run mid-propose re-spends its undrafted changes' tasks calls once.

**D13 — The harness prints citation and anchor on failure.**
`templates.harness_template` adds `@ <citation> [<anchor>]` to the stderr line and
appends ` — see <citation>` to a `failed` verdict's `reason`. Both `state` and `http`
texts change → two new `SHIPPED_DIGESTS` entries (old ones stay, never removed). An
untouched set upgrades on prepare; an edited set keeps `W_PARITY_HARNESS_KEPT`.

**D14 — Port the one upstream `spec-driven` line; record the diff.**
The specs instruction gains 1.16.1's scenario-step sentence; `schema.yaml`'s header
comment names 1.16.1 as the re-diff point. The three unchanged templates stay
byte-identical to upstream (still identical at 1.16.1). `test_legacy_port_schema` pins
the version and the new artifacts.

## Risks / Trade-offs

- **Self-reported ledger.** A `green` with a Proof is still the agent's word. Mitigation:
  the Proof is re-runnable, `verify` re-runs it, and parity remains an independent
  black-box check. [Accepted by the user.]
- **Scenario renames orphan rows.** Renaming a `#### Scenario:` heading after a row is
  filled makes it orphaned and spawns a new red row. Mitigation: `W_TESTPLAN_ORPHAN`
  names both; the fix is a one-cell edit. A fuzzy re-pair was rejected (silent
  mis-pairing is worse than a visible orphan).
- **Prompt re-keying.** Five extraction/referee prompts and the tasks prompt change
  hashes. Finished stages are safe; a run stopped mid-extract re-spends that stage
  once. Same compatibility class as `untrusted.md` in the last change.
- **v1 targets.** The Go target keeps v1 until an export is run there (not in scope).
  Its status will show every key as having no row — a warning, not an error — which is
  the intended signal. Edited schema copies stay v1 forever unless hand-ported.
- **Markdown table parsing.** Pipes inside a Scenario heading or a Proof command must be
  escaped (`\|`); the parser accepts the escape and `E_TESTPLAN` names the line when a
  row's column count is off.
- **`git` availability.** Commit recording and the fallback are best-effort: no `git`
  → empty commit, tree-only resolution, no finding.
