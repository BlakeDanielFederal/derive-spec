# Tasks

## 1. Dispositions model and store

- [x] 1.1 Add the dispositions model in `models/disposition.py`: entries (`ruleId`, `disposition` keep/change/skip/not-sure, `note`, `at`, `packet` provenance), append-only store file `.derive-spec/dispositions.json`, latest-answer-wins read, atomic write under the workspace lock, verified by store round-trip tests including a second answer overriding the first
- [x] 1.2 Report store ids the run's catalog no longer has as stale (never counted in joins), verified by a test with an extra id in the store
- [x] 1.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 2. Packet build

- [x] 2.1 Implement the deterministic flagging: `suspectedDefect` → "possible legacy bug: keep or fix"; confidence below High → "confirm as described" (with smeQuestion); `coverage.p0Unjudged` → "the P0 panel did not judge this rule"; a rule may carry several labels; verified by unit tests over a synthetic catalog covering each signal and their overlap
- [x] 2.2 Implement `packet build [--group <slug>]` (requires GROUPINGS.json): per-group item blocks (id, name, category, priority, citation, labels) with `ds2:item` / `ds2:notes` markers, the four checkboxes, and a per-group bulk question naming its clean High-confidence rule ids with keep-all / not-sure-all options only, verified by generation tests for the per-group and whole-run scopes
- [x] 2.3 Rebuild keeps recorded answers: pre-check the recorded disposition's box and reprint the recorded note verbatim, verified by a build→ingest→build test asserting the answered state survives
- [x] 2.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 3. Packet ingest

- [x] 3.1 Implement `packet ingest --stdin`: parse item blocks by markers, read checked boxes, capture notes between notes markers verbatim, and reject with `E_PACKET_UNKNOWN`, `E_PACKET_TAMPERED` (missing/duplicated markers), `E_PACKET_ANSWER` (multiple checks), `E_PACKET_NOTE_REQUIRED` (change/skip without notes), `E_PACKET_VOCAB` (a foreign box), verified by tests for each finding plus a clean ingest
- [x] 3.2 Bulk answers apply to every id the bulk block names; bulk options outside keep/not-sure are refused, verified by tests for keep-all and a refused bulk skip
- [x] 3.3 Malformed input exits 2 with the findings named; a semantically valid partial ingest records what parses and reports the rejects, verified by a CLI test over a mixed packet
- [x] 3.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 4. Propose consumption

- [x] 4.1 Load the store (when present) in `run_propose` and split each group's rules into active vs dispositioned; pass skipped rules (id, name, reason) to the proposal draft as an out-of-scope block, `change` notes to the design draft as intended decisions, `not-sure` to the design draft as spec-affecting Open Questions, verified by prompt-content tests asserting each block lands in the right artifact call
- [x] 4.2 Record each rule's disposition on its trace sidecar entry, verified by a trace test over a fixture run with a store
- [x] 4.3 Warn `W_PACKET_OPEN` per group whose flagged rules lack dispositions (warning only, never a gate), verified by a propose test with and without a store
- [x] 4.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 5. Tracker columns

- [x] 5.1 Join each run's store onto items through the citation join; record `disposition` on the item keys, verified by a rollup test where a decided rule's item carries its disposition
- [x] 5.2 Add per-feature `callsNeeded` (flagged rules) and `decided` (flagged with disposition) to rollups and STATUS.md's feature table, verified by a mixed-state test asserting both counts
- [x] 5.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 6. Status and CLI wiring

- [x] 6.1 Implement `packet status`: per group, calls needed / decided / open / stale ids, verified by a status test over a fixture run with a partial store
- [x] 6.2 Wire the `ds2 packet` command group (build/ingest/status with `--output`, `--group`, `--stdin`, `--json`, exit 0/1/2 conventions), verified by CLI tests end to end over a fixture run
- [x] 6.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 7. Documentation

- [x] 7.1 Add the packet loop to README's runbook (after grouping, before propose: build, answer, ingest — optional; the pipeline runs keep-by-default) and to the workspace section, verified by following the written commands in a scratch workspace
- [x] 7.2 Update `docs/architecture.md`: the packet loop in the pipeline description (optional steering), this change removed from next-work (change 4 remains), Mermaid strict-clean, verified by the mermaid render check
- [x] 7.3 Update the project `CLAUDE.md` conventions for the packet commands and store, verified against the after-commit documentation rules
- [x] 7.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 8. Integration

- [x] 8.1 Run `openspec validate add-disposition-packets --strict` and confirm it passes
- [x] 8.2 Run the full default suite plus `uv run pytest -m openspec`; all green
- [x] 8.3 Run `ds2 packet build` and `ds2 packet status` against the real ncr-dev run (`derived-specs/ncr-dev`) and confirm the packet lists exactly its flagged rules (defects, below-High confidence, unjudged P0s) with deterministic labels; do NOT ingest — the answers are a person's to give