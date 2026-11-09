# Tasks

## 1. Repair reasons in the journal (D5)

- [ ] 1.1 In `run_keyed`, collect each failed reply's `E_SCHEMA` messages as `{"attempt": n, "errors": [...]}` and pass `repairs=` to `journal.append_result` (an empty list on a first-attempt success); verify a unit test with a stub whose first reply is invalid journals one entry with the field path and `attempts == 2`, and a clean call journals `[]`.
- [ ] 1.2 Make every journal reader tolerate a missing `repairs` key (`result_stats`, tracker `last_call`, replay); verify the existing journals under `tests/fixtures` and a pre-field record replay with no repairs reported.
- [ ] 1.3 Surface repaired-call counts and the top error prefixes in `report.py`'s extraction section and the `ds2 status` payload; verify the stub e2e report shows `0 repaired calls` and a scripted repair shows the validator name.
- [ ] 1.4 Add cost-by-template to `report.py` and the `ds2 status` payload — per template: calls, replayed, repaired, cost — joining result records to their call records (D9); verify a stub e2e report lists every template with its call count and `$0.00`, and a scripted journal with costs sums per template.
- [ ] 1.5 Green gate: `uv run pytest -q tests/test_runner*.py tests/test_report*.py tests/test_cli.py && uv run ruff check`.

## 2. Card coercions (D6)

- [ ] 2.1 Add a `RuleCard` model validator that splits a multi-citation `source` into `source` + `alsoCited` (in order, deduped against the existing list) and still rejects a string with no citation; verify tests for two citations, three, and a plain phrase.
- [ ] 2.2 Synthesize the `smeQuestion` for a below-High card that has none, naming the rule and citation, instead of raising; verify tests for Medium/Low without a question and High without one (unchanged).
- [ ] 2.3 Verify an extractor stub reply exercising both cases is journaled after one attempt with `repairs == []`, and that `test_prompts.py`'s extractor pins are untouched (coercion is in the model, not the prompt).
- [ ] 2.4 Green gate: `uv run pytest -q tests/test_extract*.py tests/test_prompts.py`.

## 3. Cited-line excerpts (D4)

- [ ] 3.1 Add `cited_excerpt(root, citation, context=3) -> str` in `extract/pipeline.py` (or a small `extract/excerpt.py`): numbered lines clamped to the file, replacement decoding, one-line note for a missing/unreadable file or an out-of-range start; verify unit tests for the middle of a file, the first lines, past EOF, a missing file, and a line holding `RULE>>>`.
- [ ] 3.2 Extend `_rule_block(…, excerpt: str | None)` to append `cited lines:` and the excerpt inside the fence, and pass it from `referee_call`; update `referee.md` to say the lines are below and the file is the fallback; update the referee pin in `tests/test_prompts.py` on purpose; verify the rendered referee prompt holds the numbered lines inside the RULE fence and no fence marker from the source survives.
- [ ] 3.3 Change `ExtractConfig.referee_batch_size` default to 6 (bounds unchanged) and update README and `derive-spec.yaml.example` (D10); verify the config default test and that a 13-rule stub run issues three referee calls.
- [ ] 3.4 Green gate: `uv run pytest -q tests/test_extract*.py tests/test_prompts.py tests/test_config*.py`.

## 4. The P0 panel (D1, D2, D3)

- [ ] 4.1 Add `ComplianceVerdict {ruleRef, p0Justified, reason}` and `ComplianceVerdicts {verdicts}` to `models/rules.py`; keep `P0Judgement` for fidelity; verify validation tests, including an ignored extra `faithful` key.
- [ ] 4.2 Rewrite `p0_compliance.md` for a numbered, fenced batch of cards with one verdict per `ruleRef` and no `faithful`; add `compliance_call(rules, source, cfg)` (label `p0:compliance`, inputs = refs, batches of at most 32); update the compliance pin; verify the rendered prompt and the call key.
- [ ] 4.3 Rewrite `p0_fidelity.md` to carry the cited excerpt (D4) and say the file is the fallback; rename `p0_call` to `fidelity_call(rule, …)` keeping label `p0:<name>:j2`; update the fidelity pin; verify the rendered prompt holds the excerpt.
- [ ] 4.4 Change `apply_p0_panel(rule, compliance: ComplianceVerdict | None, fidelity: P0Judgement | None, *, demoted_without_fidelity: bool)` so compliance alone demotes (P1 + SME question with its reason, confidence untouched), fidelity alone caps confidence, and a missing judgment behaves as today; verify unit tests for every branch of the panel table in design D3, including "compliance missing, fidelity present".
- [ ] 4.5 Rewrite `_p0_panel`: one compliance call (budget `can_spawn(1)`; a halted or exhausted call → every P0 unjudged), demote non-survivors, then fidelity per survivor under `can_spawn(1)`, `p0_judged` incrementing per rule, checkpoints after the batch and after each fidelity; verify stub tests: 17 P0 → 1 compliance + 6 fidelity calls and `progress.p0Judged == 17`; budget exhausted after the batch → survivors in `p0Unjudged`, demoted rules P1; a skipped card → unjudged.
- [ ] 4.6 Register `W_PANEL_REKEYED` and emit it once at the start of `_p0_panel` when the journal holds an old `p0:<name>:j1` call record (D11); verify a journal seeded with old per-rule panel records warns once, re-runs the panel, and a fresh journal does not warn.
- [ ] 4.7 Verify `Budgets.run_calls` counts the batch once and the checkpoint `progress.phase == "p0-panel"` still appears between the batch and the first fidelity (extend `tests/test_checkpoints.py`).
- [ ] 4.8 Green gate: `uv run pytest -q tests/test_extract*.py tests/test_checkpoints.py tests/test_prompts.py`.

## 5. Docs and integration

- [ ] 5.1 Update README (Autonomy section: repairs are journaled and reported; the P0 panel: one compliance call, fidelity for survivors, no compliance fidelity vote; judges see the cited lines) and `docs/architecture.md` (extract-stage diagram: the panel's two steps); verify the Mermaid renders.
- [ ] 5.2 Update the project CLAUDE.md module notes for the panel, excerpts, coercions and `repairs`.
- [ ] 5.3 Full green gate: `uv run pytest -q && uv run pytest -m openspec -q && uv run ruff check && uv run ruff format --check`; `openspec validate --specs --strict` after the archive merge.
