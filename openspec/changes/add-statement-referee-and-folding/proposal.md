# Proposal

## Why

derive-spec's grounding proves that a statement cites real code, but not that the code does what the statement says. Today that semantic check is a small local model, nimble, and it is unreliable on this task:

- 25 of 29 chemistry flags were nimble misreading the code;
- nimble and clef agreed on only 36 of 63 verdicts;
- a fresh source-review subagent had to re-grade the flags by hand.

Shared behavior is also re-specified for every entry point, with nothing to fold the copies, and the RPT-011 fold was ruled in opposite directions by two judges. Finally, 219 pilot statements are unrated since priority arrived in change A.

This change borrows the code-modernization plugin's per-rule referee, its two-judge check of critical rules and its duplicate folding. They are adapted to derive-spec's split: the host agent does the model work, and the CLI verifies and records it. It also adds the text-only judge priority question deferred from change A.

## What Changes

- **Citation referee.**
  - `derive-spec referee briefs` writes one brief per live statement that has no current verdict. A brief holds the requirement, its scenarios and its cited code in context:
    - the whole method when it is at most 60 lines;
    - otherwise the cited lines ±5, plus the method's signature and annotations and every enclosing block's opening line.

    Each brief carries a check hash of the statement's text and evidence.
  - The agent runs each brief in a fresh-context subagent, using a new read-only `derive-spec-referee` agent. The agent may search the legacy source to find the code that does implement a statement.
  - `derive-spec referee record --stdin` validates and stores the verdict: `confirmed`, `refuted` or `wrong-citation`, plus `injection_suspected` and a reason. A wrong citation carries a corrected location with verbatim anchors, which the CLI checks against the source (`E_REFEREE_LOCATION`), the same way submit checks drafts.
  - A verdict for a statement revised since its brief is rejected with `E_REFEREE_STALE`.
- **P0 panel.** For each P0 statement, `referee briefs` also writes two panel briefs, slots 1 and 2. Each asks whether the P0 rating is justified and whether the requirement is faithful to the cited code. The two are answered by independent subagents and recorded through the same command.
- **Verdicts are advisory.**
  - These put a statement at rank 0 in `review list`, with the reason: a `refuted` or `wrong-citation` verdict, a failed panel answer, or suspected injection. A wrong citation's corrected location is shown as a hint for a `revise:` draft.
  - Nothing is retired or rejected automatically.
  - A revision clears the referee verdict and the panel answers, as it clears the judge's today.
- **Folding duplicates, decided by the agent.**
  - `derive-spec fold candidates` groups live statements whose cited ranges overlap in the same file, across packages, skipping message-template files.
  - `derive-spec fold --stdin [--dry-run]` applies the agent's folds (`{keep, fold, reason}`) and its `keep_separate` answers. The CLI checks that every folded statement shares an overlapping cited range with the one kept.
  - A folded statement is retired with `folded_into` pointing to the kept one, and its versions stay in the ledger. The kept entry records what was folded into it, and the folded statements' gaps and suspected defects count for the kept statement's `E_PLAN_GAPS`, so nothing they raised is lost.
  - A `keep_separate` pair never reappears as a candidate.
  - Folding replaces the gap-registry idea.
- **Judge priority question.**
  - A third text-only question for the local judge (P0 / P1 / P2), shaped like the quality question. Its examples come from statements a person rated, then from packaged defaults.
  - `judge --priority-only` back-fills it, and `judge --eval --question priority` measures it against people's ratings, writing nothing.
  - Its rating counts only when `judge_priority_counts: true` is set in `derive-spec.yaml` (default false). It then rates statements that have neither a drafted nor a person's priority (source `judge`).
  - A judge rating that differs from a drafted or person's priority is listed at rank 1 in `review list`.
- **`proposal check`** gains:
  - warnings `P_REFEREE_MISSING` (live statements without a current verdict) and `P_P0_PANEL_MISSING` (P0 statements without both panel answers);
  - the error `P_CONTRACT_DISPUTED`: a Behavior Contract statement is refuted, wrongly cited or failed the panel, and no person has accepted it since.
- **Facts, sidecar and metrics** carry the referee verdict, the panel answers, the judge's priority and fold pointers. `metrics` adds the counts.
- **Skills.**
  - A new `derive-spec-referee` skill (Claude Code, Copilot CLI, Codex) runs the briefs and records the verdicts.
  - `derive-spec-review` learns folding and the judge priority question.
  - The installer learns to install more than one agent.

**Pipeline stages touched:** a new referee stage between `judge` and `review`, plus `judge` (the priority question), `review` (the queue, folding), `submit` (revisions clear verdicts), `proposal` (facts, check) and `render` (the sidecar). Not touched: `graph`, `assign`, `context`, `handoff`.

**Out of scope:**
- closing statements against tests that ran, and the tasks generator's MockMvc fix (change C);
- `derive-spec status` and Workflow scripts (change D); the referee skill runs plain subagents;
- making the judge priority count by default;
- automatic folding without an agent's decision;
- re-refereeing on index changes, which `E_BUNDLE_STALE` and `refresh` already guard;
- running the referee from the CLI itself, which never calls a hosted model;
- a fourth `insufficient` verdict: the referee searches instead.

## Capabilities

### New Capabilities

- `statement-referee`: referee and P0-panel briefs, the recorded verdicts and their freshness, how verdicts reach the review queue, facts, sidecar and metrics, and the coverage warnings in `proposal check`.
- `statement-folding`: fold candidates from overlapping evidence, the agent's fold and keep-separate submissions, the checks and their effect on the ledger, the plan and the queue.
- `judge-priority`: the judge's text-only priority question, its examples and measurement, the setting that makes it count, and disagreement in the review queue.

### Modified Capabilities

- `behavior-contract`: adds the requirement that the contract rests on undisputed statements (`P_CONTRACT_DISPUTED`).

## Impact

- **Schemas:** a new packaged `referee-verdict.schema.json` and `fold-submission.schema.json`. `draft-submission.schema.json` and `spec-statements.schema.json` are unchanged.
- **Finding codes:**
  - new: `E_REFEREE_STALE`, `E_REFEREE_LOCATION`, `E_REFEREE_UNKNOWN`, `E_FOLD_UNKNOWN`, `E_FOLD_CONFLICT` and `E_FOLD_NO_OVERLAP` (plus `E_SCHEMA` for malformed input), `P_REFEREE_MISSING`, `P_P0_PANEL_MISSING` and `P_CONTRACT_DISPUTED`;
  - changed: `E_PLAN_GAPS` also counts folded statements' gaps and suspected defects.
- **CLI:**
  - new commands: `referee briefs [--module M --fp F | --statement ID] [--all] [--out DIR] [--json]`, `referee record --stdin [--json]`, `fold candidates [--module M[/FP]] [--json]` and `fold --stdin [--dry-run] [--json]`;
  - new flags: `judge --priority-only` and `judge --eval --question quality|priority`;
  - a new setting: `judge_priority_counts` in `derive-spec.yaml`.
- **Code:** a new `referee.py` and `fold.py`; changes to `judge.py`, `review.py`, `store.py` (helpers, revision clearing), `proposal.py`, `metrics.py`, `render/traceability.py`, `config.py`, `cli.py`, `integrations/installer.py` (more than one agent) and `judge_examples.json` (priority examples).
- **Skills and agents:**
  - a new `derive-spec-referee` skill and `derive-spec-referee` agent, as markdown for Claude and Copilot and TOML for Codex;
  - `derive-spec-review` updated;
  - the marketplace manifest lists the new skill.

  Installed copies update with `derive-spec init`; locally edited files block re-init as today.
- **Existing workspaces:** entries without verdicts read as unrefereed and without a judge priority, and no command fails. On the pilot, `proposal check` will warn `P_REFEREE_MISSING` until the referee runs. The pilot's P0 panel and contract findings stay empty until statements are rated P0.
- **Docs:** README (the referee stage, folding, the judge priority question) and `docs/architecture.md` (pipeline diagram, stage table, phase status).
