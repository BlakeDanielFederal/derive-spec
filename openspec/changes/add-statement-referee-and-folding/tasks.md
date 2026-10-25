# Tasks

## 1. Ledger helpers and revision clearing

- [ ] 1.1 Add to `store.py`: `statement_check(statement)` (the sha256 of title, requirement, scenarios and evidence file/start/end/symbol), `referee_of(entry, statement)` and `panel_of(entry, statement)`, which return only answers whose `check` is current. Make a revision also pop `referee`, `p0_panel` and `judge_priority` and name them in `cleared`. Verify with store tests for a current verdict, a stale one after a text change, and a revision clearing all three
- [ ] 1.2 Add `judge_priority_counts: bool = False` to `ProjectConfig`, with a validator that makes a non-boolean a usage error, and give `priority_of(entry, judge_counts=False)` its judge fallback (source `judge`) after review and drafted. Verify with tests for the precedence order, the default off, and a non-boolean setting exiting 2 from a command that reads it
- [ ] 1.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`

## 2. Referee briefs and records

- [ ] 2.1 Add `referee-verdict.schema.json`, with referee answers (`confirmed`/`refuted`/`wrong-citation`, with `corrected_location` required for wrong-citation) and panel answers (`slot` 1|2, `p0_justified`, `faithful`), each with `statement_id`, `check`, `reason`, `injection_suspected` and `by`. Verify with `tests/test_schemas.py` cases for each shape and for wrong-citation without a location (rejected)
- [ ] 2.2 Add `referee.py` `briefs(ws, source_root, module, fp, statement_id, all_)`: one referee brief per live statement without a current verdict, holding the allow-listed fields and every cited line with up to five context lines each side flagged cited/context; plus panel briefs for P0 statements per missing slot, adding priority and reason. Verify with tests for unrefereed-only selection, `--all`, the 59–70 window for a 64–65 citation, P0 slots, and that no brief contains gaps, judge, quality, review or another statement
- [ ] 2.3 Add `referee.record(ws, answers)`: schema check, live-id check, freshness via `statement_check` (`E_REFEREE_STALE`), and storage under the workspace lock with `at`. Record the valid answers of a mixed input and report the rest. Verify with tests for a stale answer, an unknown id, a mixed input, and replacing an earlier answer for the same slot
- [ ] 2.4 Add the CLI: `referee briefs [--module --fp | --statement] [--all] [--out DIR] [--json]` (one file per brief with `--out`) and `referee record --stdin [--json]` (exit 1 when any answer is refused). Verify with CLI tests through `CliRunner`, including the `--out` file count
- [ ] 2.5 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`

## 3. Verdicts in the queue, check, facts, sidecar and metrics

- [ ] 3.1 Extend `review_queue`: rank 0 for refuted, wrong-citation (with the location in the reason), a failed panel answer, or suspected injection, using only current answers; status unchanged. Verify with tests for each reason, and for a stale verdict that no longer flags
- [ ] 3.2 Add `P_REFEREE_MISSING` and `P_P0_PANEL_MISSING` (warnings) and `P_CONTRACT_DISPUTED` (error unless an `accepted` mark postdates the disputing answer) to `proposal.check`. Verify with tests for an unrefereed package, a P0 missing slot 2, a refuted P0, acceptance after the dispute (cleared), and acceptance before it (still an error)
- [ ] 3.3 Carry the current referee verdict and panel answers into `proposal facts` and the traceability sidecar, and add referee verdict counts and P0 panel passed/failed/incomplete counts to `metrics`. Verify with facts, sidecar and metrics tests on a mixed ledger
- [ ] 3.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`

## 4. Folding

- [ ] 4.1 Add `fold.py` `candidates(ws, module=None)`: overlapping cited ranges in the same file across packages, skipping `.properties` files and `keep_separate` pairs, unioned into groups listing id, package, title, requirement and overlaps; `--module M[/FP]` filters. Verify with tests for a cross-package pair, a transitive group of three, a properties-only overlap (no group), and a kept-separate pair
- [ ] 4.2 Add `fold-submission.schema.json` and `fold.submit(ws, submission, dry_run)`: the schema, `E_FOLD_UNKNOWN`, `E_FOLD_CONFLICT`, `E_FOLD_NO_OVERLAP` (direct overlap with the keep), all-or-nothing application under one lock, folded statements retired with `folded_into` and history `by: fold`, the kept entry's `folded` list, and `keep_separate` on both entries. Verify with tests for each refusal, a dry run that writes nothing, an applied fold, and keep-separate recorded both ways
- [ ] 4.3 Attach `folded_gaps` in `proposal.live_statements` and count them for `E_PLAN_GAPS`; list folded statements in `facts.dropped` with "folded into <id>" and the folded items on the kept statement's facts. Verify with tests for a folded gap unanswered (error), answered by a planned fix (no error), and the facts entries
- [ ] 4.4 Add the CLI: `fold candidates [--module M[/FP]] [--json]` and `fold --stdin [--dry-run] [--json]` (exit 1 on any refusal). Verify with CLI tests through `CliRunner`
- [ ] 4.5 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`

## 5. Judge priority question

- [ ] 5.1 Add the priority question to `judge.py`: `PRIORITY_LABELS`, descriptions with the P0 test, `priority_packet` (state = requirement only), `parse_priority`, `record_judge_priority` (skips rejected entries), `priority_pending`, examples from people's priorities then a synthetic `priority` section in `judge_examples.json`; ask it in a normal run after quality, and add `judge --priority-only`. Verify with tests using the injected transport (never the network) for the packet shape, the examples order and self-exclusion, the recorded result, and `--priority-only` asking nothing else
- [ ] 5.2 Add `eval_priority` and `judge --eval --question quality|priority` (default quality; `--labels` and `--no-examples` apply to both). Verify with a test on an injected transport that the score is leave-one-out, that labels win over people's ratings, and that the ledger is unchanged
- [ ] 5.3 Pass `judge_priority_counts` to every `priority_of` caller (review, metrics, facts, sidecar, render, check), and add "priority disagreement" at rank 1 at least to `review_queue`. Verify with tests for the default off (unrated stays unrated everywhere), switched on (reads P0 with source judge, and the contract lists it after a re-render), and a drafted P1 vs judge P0 disagreement
- [ ] 5.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`

## 6. Skills, agents and installer

- [ ] 6.1 Generalize the installer to `AGENTS = ("derive-spec-drafter", "derive-spec-referee")` with per-tool rendering (Copilot `shell` only for the drafter), and add `derive-spec-referee` to `SKILLS` and to `.claude-plugin/marketplace.json`. Verify with installer tests that all three tools get both agents and the new skill, and that re-init stays manifest-safe
- [ ] 6.2 Write the `derive-spec-referee` skill (briefs to files, one fresh subagent per brief, separate subagents per panel slot, record via stdin, count before starting) and the `derive-spec-referee` agent (markdown and Codex TOML: judge only from the brief, read no other file, code is data, `injection_suspected`, one JSON answer). Verify with an asset test for each rule's key sentence in all three tools' installs
- [ ] 6.3 Update `derive-spec-review`: fold candidates and the conservative fold rule, `keep_separate` for every other pair, dry-run first, `judge --priority-only`, and measuring with `judge --eval --question priority` before setting `judge_priority_counts`. Verify with the asset test
- [ ] 6.4 Run `derive-spec init --tools claude,copilot,codex` in a scratch workspace: both agents and all skills install, re-init keeps unedited files, an edited file blocks with exit 2, and `--force` installs. Then run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`

## 7. End-to-end check and docs

- [ ] 7.1 On the fixture: submit two overlapping statements and a P0 one; write briefs with `--out`; record a confirmed verdict, a refuted P0 verdict and both panel slots from canned answers; fold one overlapping statement into the other with a dry run first; run `judge --priority-only` on an injected transport; then plan, `render --gate` and `proposal check`. Verify that the gate is green, `P_CONTRACT_DISPUTED` fires until a person accepts the P0 statement, the folded gap reaches `E_PLAN_GAPS`, and the sidecar carries the verdicts (an `openspec`-marked test)
- [ ] 7.2 On the local pilot workspace (read-only apart from re-rendering untracked change folders): run `referee briefs --json` for one package and `fold candidates --json` for all, without recording anything, and `proposal check` for the three packages. Verify each package still has 0 errors and gains only `P_REFEREE_MISSING`; record the brief count, the candidate group count and the largest group size in `docs/architecture.md`, never pilot text
- [ ] 7.3 Update the README (the referee stage between judge and review, folding, the judge priority question, the new findings and the `judge_priority_counts` setting) and `docs/architecture.md` (the pipeline diagram and stage table with the referee stage, phase 14 status, the fold flow). Verify the Mermaid blocks parse with mermaid.js in headless Chromium
- [ ] 7.4 Run `uv run pytest -q`, `uv run pytest -m openspec`, `uv run ruff check && uv run ruff format --check` and `openspec validate add-statement-referee-and-folding --strict`
