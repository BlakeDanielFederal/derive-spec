# Tasks

## 1. The legacy line grammar (D1, D4)

- [x] 1.1 Add a models-only module (`spec_grammar.py`, which also takes over the requirement-key grammar from `reconcile`, re-exported there; the fence tracker moves to `textio`) with `legacy_line(key, card) -> str` (D1's shape: citation as the card holds it, anchor via `one_line(…, 160)` without backticks, other ranges via `one_line(…, 200)` minus repeats of the citation and duplicates), `stamp(spec_text, cards_by_key) -> str` (removes any existing `**Legacy**:` lines, then writes one line per name key the cards hold, each followed by a blank line, before the block's first `####` heading outside a fence, else at the block's end), `strip(spec_text) -> str`, and `read_line(line) -> LegacyRef(key, ranges, anchor)` (tolerant: first evidence key, backticked spans that full-match `CITATION_RE`, the span after ` in `); verify unit tests for RULE-012's exact line, a two-key requirement, RULE-005's repeated sighting dropped, a card with no anchor, a fenced `####` that is not a scenario, a block with no scenario, a draft's own line replaced, `stamp` idempotent, and the property `strip(stamp(x)) == x` over every spec under the repo's `openspec/` tree (its requirement names keyed; `tests/fixtures/` holds no specs) and the stub drafts.
- [x] 1.2 Green gate: `uv run pytest -q tests/test_legacy_line.py && uv run ruff check`.

## 2. Propose writes the line (D2, D3)

- [x] 2.1 In `_propose_one.draft()`, pass specs content through `stamp` with the group's cards before `write_text_atomic`; verify a stub propose writes one line per key into every drafted spec, with values equal to the cards', and that the gate passes.
- [x] 2.2 Make `_read_dependency("specs")` return `strip(file)`; verify a test captures the tasks call's prompt and key for a change and shows no `**Legacy**:` line in its `SPECS` fence and the same key as a draft of the same content without stamping.
- [x] 2.3 Verify the free backfill: a stub run proposed with stamping disabled (monkeypatched `stamp` = identity), then `ds2 propose <run> --only <slug> --redraft` with stamping on, makes zero runner calls (status `calls` replay count only), passes the gate, and writes the lines; and a resume of a done run changes no spec sha256.
- [x] 2.4 Verify a spec line and the acceptance entry `parity prepare` writes for the same key name the same ranges (set equal) on the stub run, so the run itself never drifts (D5 alternative c).
- [x] 2.5 Add an `-m openspec` test: a change whose requirement has a 480-character description plus its legacy line passes `openspec validate <change> --strict`, and the same description plus 25 characters of prose fails it; verify on the real CLI.
- [x] 2.6 Green gate: `uv run pytest -q tests/test_propose_pipeline.py tests/test_e2e_stub.py tests/test_prompts.py && uv run pytest -m openspec -q -k legacy && uv run ruff check` (prompt pins must not move).

## 3. Reconcile reads the line, reports drift, and quiets citation-only fixes (D4, D5, D9)

- [x] 3.1 In `read_requirements`, read `**Legacy**:` lines outside fences into `Requirement.legacy` and leave them out of `text` and `scenarios`; verify `tests/test_reconcile.py`: lines added to every requirement of an exported change classify every key `untouched` with tier `verified`; editing only a line's range is `untouched`; `parity prepare <target>` regenerates the same ledger rows.
- [x] 3.2 Register `W_SPEC_CITATION_DRIFT` in `findings.py` and report it from `_reconcile_change` per D5 (set comparison with the entry's `Citation:` + `Also cited:`, anchor ignored; no key or a foreign key is drift; a key without an entry gets none); verify tests for the fixed-evidence case naming both ranges with exit 1, the line under the wrong requirement, specs without lines quiet, an anchor-only difference quiet, and the registry test.
- [x] 3.3 Per D9, have `read_entries` keep each entry's compared text without its `Citation:` line beside `text`, and have `_reconcile_change` report `W_HANDOFF_SPEC_STALE` for an `evidence-only` key only when those differ between the run copy and the target copy; verify `tests/test_reconcile.py`: a `Citation:`-only fix with a matching `**Legacy**:` line is `evidence-only` with its ranges checked and no finding (check exits 0 when nothing else is found); the same fix with the line left on the old range reports only `W_SPEC_CITATION_DRIFT`; a fix to `Citation:` and `Then:` still warns `W_HANDOFF_SPEC_STALE`; the key's recorded verdict is no longer current (`verdict_is_current` false; `parity status` warns `W_PARITY_STALE`); the existing `Then:`-only stale test is unchanged.
- [x] 3.4 Green gate: `uv run pytest -q tests/test_reconcile.py tests/test_handoff.py tests/test_findings.py tests/test_parity_ledger.py && uv run ruff check`.

## 4. The legacy-port schema (D6)

- [x] 4.1 Edit the bundle: a port-rules bullet in the specs instruction (shape, one per key, mirrors the acceptance entry, not requirement text, a citation fix updates both), the anchor clause on the "Avoid in specs" bullet, and the `**Legacy**:` line in `templates/spec.md` between requirement text and scenario; `version` stays 2; verify `tests/test_legacy_port_schema.py` asserts the bullet, the clause, and the template line, and `openspec schema validate legacy-port` passes on the real CLI (`-m openspec`).
- [x] 4.2 Verify `tests/test_handoff.py`: an export into a target whose installed schema files match the record replaces them with the new bundle; an edited copy is kept with `W_HANDOFF_KEPT`.
- [x] 4.3 Add an `-m openspec` test: a hand-written port change in a handed-off target with a `**Legacy**:` line and a 480-character description passes `openspec validate <change> --strict`; verify on the real CLI.
- [x] 4.4 Green gate: `uv run pytest -q tests/test_legacy_port_schema.py tests/test_handoff.py && uv run pytest -m openspec -q && uv run ruff check`.

## 5. Docs and a real-run check

- [x] 5.1 README: the line in the propose output description, the legacy-port section (artifact table note and the fork-additions list), `W_SPEC_CITATION_DRIFT` in the handoff check findings, a citation-only entry fix no longer warning `W_HANDOFF_SPEC_STALE`, and the redraft backfill with its two conditions; verify every command shown runs as written in a scratch workspace.
- [x] 5.2 `docs/architecture.md`: the line in the propose and handoff-check diagrams and a section for this change; project CLAUDE.md module notes; verify the Mermaid renders.
- [x] 5.3 Dogfood on a scratch copy of the third Flask run (never the real run): redraft one change with `--only <slug> --redraft`, confirm zero runner calls in `ds2 status --json`, a legacy line per key matching `analysis/rules_result.json`, and `openspec validate <change> --strict` passing; record the result in the PR description, not in the run. (Done 2026-11-09 on `user-account-management`: 0 paid calls, 4 journal replays, 11/11 lines equal to the catalog's, strict validate green, other changes byte-identical; the result is kept in the local CLAUDE.md for the PR description, which the workflow follow-up writes.)
- [x] 5.4 Full green gate: `uv run pytest -q && uv run pytest -m openspec -q && uv run ruff check && uv run ruff format --check`.

## Workflow follow-up

- Verify, archive, and sync the change on the branch, so the PR carries the merged main specs; then check `openspec validate --specs --strict`.
- Push the branch `add-legacy-reference-in-specs` to origin and open a PR into `main`.
