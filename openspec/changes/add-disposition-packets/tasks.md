# Tasks

## 1. The dispositions store

- [ ] 1.1 Implement the dispositions store (`dispositions.py`): append-only JSONL at `.derive-spec/dispositions.jsonl` with `{statement_id, disposition, note, decided_by, at, seq, scope}`, latest-per-statement on read, `--json` current-disposition lookup, verified by tests for append/latest-wins/verbatim notes and store separation from review marks
- [ ] 1.2 Add the packet-ingest packaged schema (answers + context answers + note shapes) with errors() support, verified by schema tests incl. vocabulary rejection
- [ ] 1.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 2. Packet build and labels

- [ ] 2.1 Implement the deterministic label function (grounded suspected_defect, judge partial/contradicted, unresolved dispute, draft-only absence; empty = bulk-eligible) shared with the tracker, verified by unit tests over crafted ledger/statement states for every label and the empty case
- [ ] 2.2 Implement `packet build` (--module/--fp and --all): marker-driven markdown (ds-item/ds-notes/ds-question markers, four checkboxes, notes region), per-slice and repo-wide scopes, restoring checked boxes and recorded notes from the store, written under `<output root>/packets/`, verified by build tests asserting markers, labels, answer restoration and the output-resolution home
- [ ] 2.3 Implement context questions in the repo-wide packet (proposed from plan themes, ds-question markers, person answers recorded with scope:context), verified by a build+ingest round trip on a crafted plan
- [ ] 2.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 3. Ingest and validation

- [ ] 3.1 Implement `packet ingest --stdin` (and `--packet PATH`): marker relocation check (E_PACKET_MARKER), unknown id (E_PACKET_UNKNOWN_ID), vocabulary scan (E_PACKET_VOCAB), requirement-hash staleness (E_PACKET_STALE), schema-invalid structure = exit 2, semantic rejects exit 1 with valid answers in the same packet still recorded, verified by tests for each rejection plus the mixed-input case
- [ ] 3.2 Verify ingest never touches statements: assertions that status, text, review marks and verdicts are unchanged after recording answers, covered in the ingest tests
- [ ] 3.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 4. Downstream consumers

- [ ] 4.1 Wire skip into render/facts: a skipped live statement renders no requirement, `proposal facts` lists it under dropped with the recorded reason, `render` puts it in the proposal's out-of-scope section with reason and decider, verified by a render test on a skipped statement
- [ ] 4.2 Wire change and not-sure into `proposal submit`: seeding a decision (note as context, if_unanswered conservative keep) and a spec_affecting deferred question, idempotent on re-submit, verified by submit tests asserting the seeded shapes and re-submit stability
- [ ] 4.3 Add `P_PACKET_OPEN` to `proposal check` (warn with count) and `E_PACKET_OPEN` refusal to `proposal submit` naming undecided live statements, verified by check/submit tests at each state
- [ ] 4.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 5. Tracker columns and CLI

- [ ] 5.1 Extend `tracker build`: per-item `calls_for` and `disposition` keys, per-slice `calls_needed`/`calls_decided` rollups and STATUS.md columns, reusing the shared label function, verified by tracker tests over a mixed-disposition package
- [ ] 5.2 Wire the `packet` CLI group (build/ingest/list with --json, --root, exit 0/1/2 conventions), verified by CLI end-to-end tests including the packets-home location
- [ ] 5.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 6. Skills and documentation

- [ ] 6.1 Update the `derive-spec-proposal` skill text (build the packet after judge/referee, ingest before planning; skip/change/not-sure effects) and `derive-spec-review` (dispositions are separate from review marks), verified by installer tests for all three tools
- [ ] 6.2 Add the packet stage to README's runbook (between referee and proposal) and the workspace section, verified by following the written commands in a scratch workspace
- [ ] 6.3 Update `docs/architecture.md` (packet stage in the pipeline description and day-in-the-life diagram; this change out of next-work, change 4 remains), Mermaid strict-clean, verified by the mermaid render check
- [ ] 6.4 Update the project `CLAUDE.md` conventions/layout for the packet commands, store and stage, verified against the after-commit documentation rules
- [ ] 6.5 Run `uv run pytest -q`, `uv run ruff check && uv run ruff format --check`, and `derive-spec init --tools claude --force` in a scratch workspace (skills changed); all green

## 7. Integration

- [ ] 7.1 Run `openspec validate add-disposition-packets --strict` and confirm it passes
- [ ] 7.2 Run the full default suite plus `uv run pytest -m openspec`; all green