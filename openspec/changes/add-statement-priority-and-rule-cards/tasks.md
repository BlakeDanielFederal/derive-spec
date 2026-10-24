# Tasks

## 1. Draft fields and ledger storage

- [ ] 1.1 Add to the draft definition in `draft-submission.schema.json`: optional `priority` (`P0`|`P1`|`P2`), `priority_reason`, `example` (`given`/`when`/`then` strings, all required when present), `parameters` (array of `{name, value}`), `edge_cases` (array of strings) and `suspected_defect` (string). Add an `if`/`then` that requires a non-empty `priority_reason` when `priority` is `P0`. Verify with `tests/test_schemas.py` cases for each field accepted, `P3` rejected, `P0` without a reason rejected, and a draft with none of the fields accepted
- [ ] 1.2 Strip the new fields in `submit.py` with `draft_key` and `absence`, so they never reach the SpecStatements document; return `W_PRIORITY_MISSING` for a draft without `priority`, on both dry-run and real submits. Verify with submit tests asserting the statements file holds none of the fields and still validates, and that the warning appears in both modes
- [ ] 1.3 In `store.py`, add `priority_of(entry)` (review over drafted over `unrated`) and `rule_card_of(entry)`. Make `upsert_statement` take `priority` and `rule_card`, write them as in design decision 2, and on a revision record the replaced drafted priority and card in the new `versions` item before replacing or removing them. Verify with store tests for insert, revise-with-new-card, revise-without-card (both removed, old values in `versions`) and helper defaults on an entry written before this change
- [ ] 1.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`

## 2. Grounding the card and comment-only evidence

- [ ] 2.1 In submit, run the existing literal grounding over the card's `parameters` (names and values), `edge_cases` and `suspected_defect` against the draft's evidence, rejecting with `E_LITERAL_UNGROUNDED` naming the card field; skip `example`. Verify with tests for an invented number in `parameters` (rejected), a grounded quoted message in `edge_cases` (accepted) and an invented case number in `example` (accepted)
- [ ] 2.2 Add `W_EVIDENCE_COMMENT_ONLY` to the core verifier, classifying whole lines per extension (Java/JS/TS `//` and `/* */`, HTML/XML `<!-- -->`, SQL `--` and `/* */`, properties `#` and `!`, block state read from the file start). Warn only when every cited line of every range is blank or comment. Verify with tests for a Javadoc-only citation (warned), code plus comment (not warned), a properties `key=value` line (not warned), a line inside a multi-line block (warned) and an unknown extension (not warned); confirm both `submit --dry-run` and `derive-spec verify` report it
- [ ] 2.3 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`

## 3. Review queue and metrics

- [ ] 3.1 Add `--priority P0|P1|P2` to `review set`, storing `entry["review"]["priority"]` with the note as its reason; an unknown value exits 2 and writes nothing. Verify with CLI tests for an override that wins over the drafted value, a bad value (exit 2, ledger unchanged), and a later revision clearing it with the review mark
- [ ] 3.2 Change `review_queue`: rank 0 with reason "suspected defect" when the card has one; sort by `(rank, P0<P1<P2<unrated, inferred first, id)`; set each item's `priority` to `P0`/`P1`/`P2`/`unrated` and move the old high/normal value to `urgency`; the text line shows `[urgency] [priority]`. Verify with tests for P0 before P2 at equal rank, the `urgency` field carrying high/normal, the basis tiebreak under equal priority (the two modified statement-basis scenarios), a supported statement with a suspected defect at rank 0, and `review list` text output
- [ ] 3.3 Add `by_priority` (unrated included) and a count of statements with a card to `metrics` and its text view. Verify with a metrics test on a mixed ledger
- [ ] 3.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`

## 4. Digest, facts and sidecar

- [ ] 4.1 Add `priority` and `rule_card` to each `existing_statements` digest entry in `context.build`, and show priority plus a one-line "suspected defect" note in the text view's existing-statements block. Verify with a bundle test where one existing statement has a card, and confirm a bundle built before this change renders unchanged
- [ ] 4.2 Add `priority`, `rule_card` and `suspected_defects` (current plus earlier, deduplicated) to each statement in `proposal facts`. Verify with a facts test on a revised statement whose earlier version carried a different defect
- [ ] 4.3 Add `priority` and `rule_card` to each requirement in the traceability sidecar. Verify with a render test reading the sidecar JSON, including an old entry that reads as unrated with an empty card
- [ ] 4.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`

## 5. Plan checks and rendering

- [ ] 5.1 Attach `suspected_defects` in `proposal.live_statements` and count them in `verify_plan`'s `E_PLAN_GAPS` with gaps and prior gaps. Verify with tests for an unanswered current defect (error), a defect answered by a planned fix (no error), and a defect removed by a revision but never answered (still an error)
- [ ] 5.2 Render `## Behavior Contract` in `proposal_md` after When Users Get It: the live P0 titles in theme order, each with the computed decision or planned-fix pointer; omit the section when there is no P0. Verify with render tests for three P0 statements with one under decision 2, a package with no P0, and an unchanged `P_PROPOSAL_LONG` word count
- [ ] 5.3 Add the contract findings to `proposal.check`: `P_CONTRACT_SECTION` (missing section or a P0 title absent), `P_CONTRACT_NEEDS_EDITS`, `P_CONTRACT_UNREVIEWED`, `P_PRIORITY_UNRATED` and `P_P0_SHARE` against the new `p0_share_max` setting (a `ProjectConfig` field, default 0.25; exit 2 naming the key when it is not a number greater than 0 and at most 1). Verify with check tests for each, plus a stale render after a priority change that fails until re-rendered, `p0_share_max: 0.5` silencing a 30% share, and `p0_share_max: 2` exiting 2
- [ ] 5.4 Render `## Rule Details` in `design_md` after the planned fixes: one entry per carded statement under its title, showing the example labelled illustrative, parameters as a table, edge cases as a list, and the suspected defect as a pointer to the plan item that answers it; omit it when no statement has a card. Verify with render tests, and assert that `spec.md` is byte-identical with and without cards
- [ ] 5.5 Run `uv run pytest -q`, `uv run pytest -m openspec` (the rendered package still passes `openspec validate --strict`), and `uv run ruff check && uv run ruff format --check`

## 6. Skills and agents

- [ ] 6.1 Update `derive-spec-draft` to version 1.5, per design decision 10: the card fields with one compact example; the priority scale and P0 test with the one-in-four rule; the granularity rule replacing "One testable behavior per statement"; `suspected_defect` for probable defects (questions stay gaps); the planted-instruction rule beside the DATA rule. Verify with an asset test asserting each rule's key sentence is present and the version reads 1.5
- [ ] 6.2 Carry the same rules into the Claude/Copilot drafter agent (`derive-spec-drafter.md`) and the Codex agent (`derive-spec-drafter.codex.toml`), and teach `derive-spec-proposal` to answer suspected defects and keep the Behavior Contract on reviewed statements. Verify with the same asset test covering all three files
- [ ] 6.3 Run `derive-spec init --tools claude,copilot,codex` in a scratch workspace: confirm 1.5 installs for all three, that re-init keeps unedited files, and that an edited file blocks with exit 2
- [ ] 6.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`

## 7. End-to-end check and docs

- [ ] 7.1 On the fixture, submit a carded P0 draft (with dry-run first), then `revise:` it without a card, mark it reviewed, render with `--gate` and run `proposal check`. Verify that the gate is green, the contract and Rule Details render, the sidecar carries priority, and `proposal check` reports only the expected findings
- [ ] 7.2 Run `proposal check` for the three pilot packages in the local pilot workspace (read-only apart from re-rendering their untracked change folders). Verify each still has 0 errors and gains only `P_PRIORITY_UNRATED`; record the counts in `docs/architecture.md`, never pilot text
- [ ] 7.3 Update the README findings list, the draft-field reference, the `p0_share_max` setting and the `review list` `priority` → `urgency` move, and `docs/architecture.md` (submit stage, proposal rendering, phase status, Mermaid diagrams where the ledger or proposal flow changes). Verify the Mermaid blocks still parse
- [ ] 7.4 Run `uv run pytest -q`, `uv run ruff check && uv run ruff format --check` and `openspec validate add-statement-priority-and-rule-cards --strict`
