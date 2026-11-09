# Proposal

## Why

The extraction stage is 61% of a run's spend, and a third of the whole run goes to
the P0 panel: two agentic `claude -p` calls per P0 rule, 34 calls for 17 rules in the
Flask runs ($5.59 of $17.83). Measured against the journals of the two complete Flask
runs, much of that work is redundant:

- The compliance judge is told *not* to read code — it judges the rule as stated —
  yet it runs as 17 separate agentic sessions for what is one classification over 17
  short cards. It demoted 10 and 11 of them.
- The fidelity judge then re-reads source for every P0, including the ones compliance
  had already demoted: 6 of 17 and 9 of 16 fidelity calls landed on demoted rules and
  every one came back `faithful` — the call changed nothing. P1 rules never get a
  fidelity read, so reading a freshly demoted one is inconsistent as well as wasted.
- The compliance judge also answers `faithful` without evidence (once `false` across
  both runs, against fidelity's 11).
- Fidelity and the referee both open the cited file to re-derive the behavior; the
  second read is the duplicated cost, not the second opinion.
- 4 of 6 and 6 of 6 lens calls spent a full second attempt — a complete re-mining of
  the tree — because the first reply failed schema validation, and the journal does
  not record why, so nothing can be tuned.

None of the findings these layers produce are wrong; the catalog should come out the
same. What changes is how many calls and how many file reads it takes to get there.

## What Changes

- **One batched compliance call** over all P0 cards (fenced, numbered like the
  consolidation prompt) replaces the per-rule compliance calls; its verdict carries
  `p0Justified` and `reason` per card and **no `faithful`**.
- **Fidelity only for survivors**: a rule the compliance judge did not keep at P0 is
  demoted without a fidelity read; survivors get the per-rule fidelity call as today.
  `apply_p0_panel`'s semantics are unchanged — demote to P1 with an SME question unless
  both judges justify P0; confidence at most Medium with an SME question unless
  fidelity finds the card faithful; a missing judgment keeps P0, caps confidence, and
  records `coverage.p0Unjudged`.
- **Cited lines embedded**: ds2 reads each cited range (± a few lines of context) from
  the legacy root and embeds it, fenced as untrusted data with line numbers, in the
  fidelity prompt and in each referee card; the judges answer from the prompt with tool
  reads as the fallback. A range that cannot be read embeds a one-line note instead.
- **Repair reasons journaled**: every result record gains `repairs`, the schema errors
  each failed reply produced, so the validators that cost re-mining can be named from a
  real run.
- **Two coercions instead of repairs**: a `source` holding several citations becomes the
  first as `source` with the rest in `alsoCited`; a below-High confidence with no
  `smeQuestion` gets a synthesized placeholder question naming the rule. Both are
  deterministic and recorded on the card.
- The three prompt pins (referee, fidelity, compliance) move on purpose; extractor and
  lens prompts and keys are unchanged.
- **Cost by template** in PIPELINE_REPORT.md and `ds2 status`: calls, repairs and cost
  per call template from the journal, so the expected effect (D8) is checked on the
  next real run without a script.
- **Referee default batch of 6** (was 8): each card now carries its excerpt, so the
  default shrinks a little; `referee_batch_size` stays tunable.
- **A one-time warning on a mid-panel resume**: a run whose journal holds per-rule
  compliance results under the old keys warns `W_PANEL_REKEYED` once and re-runs the
  panel; nothing is replayed from the old keys.

Out of scope: data objects stay a separate pass; deterministic propose-stage drafts
(dropped by the user); a replay shim for per-rule panel results already journaled —
new runs only, finished stages never re-run, a run stopped mid-extract re-spends its
panel and referee calls once with a warning (D7, D11). Design decisions D1–D11.

## Capabilities

### New Capabilities
_None._

### Modified Capabilities
- `rule-extraction`: the batched compliance verdict and its shape, fidelity only for
  survivors, cited lines embedded in referee and fidelity prompts, the two card
  coercions.
- `runner-calls`: repair reasons journaled on every result record.
- `run-report`: calls, repairs and cost per template in the report and status payload.
- `run-lifecycle`: the one-time `W_PANEL_REKEYED` warning on a mid-panel resume.

## Impact

- `extract/pipeline.py` (`_p0_panel`, `p0_call` → `compliance_call` + `fidelity_call`,
  `referee_call`, `_rule_block`, a `cited_excerpt` helper), `extract/catalog.py`
  (`apply_p0_panel` takes the batch verdict), `models/rules.py` (`ComplianceVerdicts`,
  `P0Judgement` for fidelity only, `RuleCard` coercions), `prompts/p0_compliance.md`,
  `p0_fidelity.md`, `referee.md`, `runner/__init__.py` (`repairs` on
  `append_result`), `state.py` (journal readers tolerate the field), `report.py` /
  `status` (repair counts surfaced), README (autonomy section, P0 panel, journal),
  `tests/test_prompts.py` pins, `tests/test_extract*.py`, `tests/test_runner*.py`.
- Expected effect on a Flask-sized run (D8): the panel from 34 calls to ~7 and from
  ~$5.6 to ~$1.0; the referee's and fidelity's tool reads largely gone; one re-mining
  per lens avoided when the suspected validators are the cause. Same catalog.
- Compatibility: the panel's call keys change (`p0:compliance` once; `p0:<name>:j2` per
  survivor), and the referee/fidelity prompts re-key. Finished extract stages never
  re-run; a run stopped mid-extract re-spends those calls once. Checkpoint `progress`
  keeps `p0Total`/`p0Judged` meaning; the batch call counts as one call.
