# Design

## Context

- `_p0_panel` (extract/pipeline.py) loops the confirmed P0 rules; per rule it checks
  `budgets.can_spawn(2)`, issues `p0_call(rule, 1)` (compliance) and `p0_call(rule, 2)`
  (fidelity), both validated as `P0Judgement {p0Justified, faithful, reason}`, then
  `catalog.apply_p0_panel(rule, compliance, fidelity)`. Keys: `p0:<name>:j1|j2`.
- `apply_p0_panel`: both judgments missing → keep P0, confidence ≤ Medium, SME question,
  `coverage.p0Unjudged`; not both justify → P1 + SME question with the dissenting
  reason; not both faithful → confidence ≤ Medium + SME question.
- `referee_call` fences one `_rule_block` per card (ruleRef, name, category/priority,
  source, anchor, plainEnglish, given/when/then) and tells the model to open the file.
- `run_keyed` (runner/__init__.py) already has the `E_SCHEMA` findings for each failed
  reply (field path + message) when it builds the repair prompt; it journals only
  `attempts`, `cost_usd`, `duration_s`. `Journal.result_stats` reads `attempts`/`cost_usd`
  and tolerates missing keys.
- `RuleCard._source_is_one_citation` and `_sme_question_below_high` raise; each raise
  is a full repair round — for a lens call, a complete re-exploration of the tree.
- Measured (two Flask runs): compliance demoted 10/17 and 11/16; fidelity on demoted
  rules came back faithful 6/6 and 9/9; compliance `faithful: false` once in 33 cards;
  lens repairs 4/6 and 6/6 (~$1.1–1.6 per run).
- The consolidation prompt already shows the batch pattern: a numbered, fenced
  `CATALOG` list with indices in the reply.

## Goals / Non-Goals

**Goals:**
- Same catalog, fewer calls and fewer file reads: the panel's demotion and
  confidence semantics are unchanged.
- Make repair cost visible so the next tuning is measured, not guessed.
- Stop paying a re-mining for the two validator failures a deterministic rule can fix.

**Non-Goals:**
- Changing which rules are P0 or how the judges reason.
- Replaying per-rule panel results already journaled under the old keys.
- Touching the extractor/lens prompts or keys, data objects, or the propose stage.

## Decisions

User-confirmed 2026-11-08: D1 fixed cap of 32; D3 demoted rules keep their confidence;
D4 ±3 lines inside the RULE fence; D5 error lines only; plus D9–D11 below, chosen over
the drafted defaults.

**D1 — One compliance call over all P0 cards; verdicts by `ruleRef`.**
`compliance_call(rules)` renders `p0_compliance.md` with the cards fenced and numbered
(`_rule_block(full=True)` each, like consolidation) and validates
`ComplianceVerdicts {verdicts: [{ruleRef, p0Justified, reason}]}`, matched by
`rule_ref(rule)` as the referee does. Key label `p0:compliance`; inputs carry the refs.
A card with no verdict is "judge missing" for that rule. Rejected: batching by eight like
the referee — compliance reads no files, so prompt size is the only limit, and 17 cards
is small; chunk at 32 as a safety cap (`p0_compliance_batch_size` is not a config knob).

**D2 — Compliance loses `faithful`.** The prompt stops asking; the model drops the
field. `apply_p0_panel(rule, compliance: ComplianceVerdict | None, fidelity:
P0Judgement | None)` reads faithfulness from `fidelity.faithful` only. An extra
`faithful` key in a compliance reply is ignored (pydantic default: unknown keys ignored).

**D3 — Fidelity only for survivors; demotion needs no second read.** After the batch:
rules not justified are demoted immediately (`apply_p0_panel` with `fidelity=None` but a
present compliance verdict → P1, SME question from the compliance reason, confidence
untouched by fidelity). Survivors get `fidelity_call(rule)` (key `p0:<name>:j2`, same
`P0Judgement`), guarded by `can_spawn(1)`; a survivor the budget cannot read keeps P0 at
≤ Medium with `p0Unjudged`, as today. `p0_judged` increments per rule after its final
judgment so `progress.p0Judged` still counts rules, not calls. Rejected: keeping the
fidelity read on demoted rules "for the confidence signal" — P1 rules never had one.

**D4 — Cited lines embedded, fenced, with a fallback note.** `cited_excerpt(root,
citation, context=3)` returns `NNN | text` lines for `[start-ctx, end+ctx]` clamped to
the file, decoding with replacement, or a single `(cited lines could not be read: <why>)`
line for a missing/unreadable file or an out-of-range start. `_rule_block(…,
excerpt=True)` appends `cited lines:` and the excerpt inside the RULE fence (the fence
strips inner markers; the untrusted block already names any fence as data). Fidelity
renders the same block. Prompts say "the cited lines are below; open the file only to see
more." Rejected: a separate `<<<SOURCE` fence per card (nested fences are not a thing
`fence()` supports) and embedding whole files (defeats the purpose).

**D5 — `repairs` on every result record.** `run_keyed` collects, per failed reply, the
`E_SCHEMA` messages (already computed) as `{"attempt": n, "errors": [...]}` and passes
`repairs=` to `append_result`; a first-attempt success writes `[]`. Readers
(`result_stats`, tracker's `last_call`, `report`) treat a missing key as `[]`. Report and
`ds2 status` add "repaired calls" and the top error prefixes (text before the first `:`)
to the extraction section. Rejected: journaling the failed reply text (size, and it may
hold mined content; the error line is enough to name the validator).

**D6 — Coerce the two known validators.** `RuleCard`: a `before` validator on `source`
that finds every `CITATION_RE` match in the string and, when more than one, sets
`source` to the first and appends the rest to `alsoCited` (a `model_validator` so both
fields are touched together); a string with no match still raises. `smeQuestion`: when
confidence is below High and the question is empty, set `"Confirm <name> as described;
the extractor was not confident about the behavior at <source>."` instead of raising.
Both are recorded on the card as data; nothing is hidden. The design does not claim
these are the only failing validators — D5 is what tells us, on the next real run.

**D7 — New runs only.** The compliance key and label change, fidelity keys stay
`p0:<name>:j2`, referee and fidelity prompts re-key (three `test_prompts.py` pins). A
finished extract never re-runs; a run stopped mid-panel re-spends the panel once. No
shim reads old `j1` results into the batch. Same policy as the last two changes.

**D8 — Expected effect, stated so it can be checked.** Flask-sized run: panel 34 → ~7
calls, ~$5.6 → ~$1.0; referee/fidelity tool reads mostly gone; one lens re-mining
avoided wherever the two coerced validators were the cause. The catalog's rules,
priorities and confidences are unchanged by construction (D2 removes one evidence-free
demotion path, which may *raise* a confidence that compliance alone had lowered).

**D9 — Cost by template in the report and status.** `report.render_report` and the
`status` payload read the journal's result records joined to their call records and
show, per template: calls, replayed, repaired, cost. This is how D8 gets checked after
the next real run. Rejected: an ad-hoc script (measured twice already this way; it
should be a product surface).

**D10 — Referee default batch 6.** `ExtractConfig.referee_batch_size` default 8 → 6 so
the excerpt-bearing cards keep the referee prompt about the size it is today; the
knob and its 1–32 bounds are unchanged; README and the example config follow. Two more
referee calls on a Flask-sized run, each smaller.

**D11 — Warn once on a mid-panel resume.** At the start of `_p0_panel`, if the journal
holds a call record labelled `p0:<name>:j1` (the old per-rule compliance key), extract
records `W_PANEL_REKEYED` once ("journaled per-rule P0 panel results were not reusable;
the panel runs again") and proceeds. No result is read from the old keys. Rejected: a
replay shim mapping old `j1` verdicts into the batch (more code for runs stopped in a
~2-minute window).

## Risks / Trade-offs

- **Batch judgment quality.** One prompt judging 17 cards could be lazier than 17 focused
  sessions. Mitigation: the cards are short and self-contained; a missing verdict is
  "judge missing" (keeps P0), never a silent demotion; the 32-card cap bounds prompt size.
- **Fidelity trusts the excerpt.** With the lines embedded, the judge may stop opening
  the file for surrounding context. Mitigation: ±3 lines, the anchor named, and the
  prompt keeps the tool read as the fallback for "more".
- **Coercion hides a bad extractor habit.** A multi-citation source is now accepted
  silently. Mitigation: it is recorded as `alsoCited`, and `repairs` would have shown the
  pattern anyway; the card is not weaker for it.
- **Report shape.** Adding repair counts to PIPELINE_REPORT.md changes its text; the
  stub e2e pins may need updating.
