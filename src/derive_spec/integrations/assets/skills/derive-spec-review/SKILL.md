---
name: derive-spec-review
description: Run the Ollama decision-model judge over verified statements, present verdicts and the review queue to the human, and record their accept / needs-edits / rejected decisions. Use when the user asks to judge, review, or check whether the extracted specs match the code.
license: Apache-2.0
compatibility: Requires the derive-spec CLI on PATH, a source root configured, and a local Ollama server — 0.35+ with `nimble` pulled (the default decision model, fully local). Cloud models like `clef:cloud` need 0.40.5+ signed in to ollama.com (set DERIVE_SPEC_JUDGE_MODEL=clef:cloud).
allowed-tools: Bash(derive-spec:*)
metadata:
  author: derive-spec
  version: "1.3"
---

# derive-spec-review

The verifier proves the citations are real; the judge decides whether the cited code actually supports the
claim. You drive the loop: judge, present, and record the human's decisions. The judge is an Ollama decision
model (default `nimble`, fully local; a `:cloud` model like `clef:cloud` is called through the local server,
which forwards the requirement and cited code to ollama.com) — never draft verdicts yourself.

## Workflow

1. `derive-spec judge --dry-run --json` — list what would be judged (id, module/fp, title) without asking
   the model. Confirm the batch with the user before running it.
2. `derive-spec judge --json` — per statement, one System One request for a `verdict`
   (supported / partially_supported / unsupported / contradicted) and a `support` probability, and a
   second for a `quality` label: business_rule, implementation_detail (legacy mechanics — URLs, wrapper
   classes, transactions, UI parameters) or legacy_quirk (a probable defect written as if required).
   `--quality-only` labels statements judged before the quality question existed. A third request rates
   priority (P0 / P1 / P2) from the requirement text; `--priority-only` back-fills it for statements drafted
   before priority existed. The judge's priority is a suggestion: it counts only once the user has measured it
   (step 6) and set `judge_priority_counts: true` in derive-spec.yaml, and it never overrides a drafted or
   person's priority — a disagreement shows in the queue as "priority disagreement". If the CLI
   errors with "cannot reach the Ollama judge", stop and tell the user to start Ollama and pull the model
   (`ollama serve`, `ollama pull nimble`); if it reports the server refused a cloud model (only when
   DERIVE_SPEC_JUDGE_MODEL is set to one), tell them to update Ollama to 0.40.5+ and run `ollama signin`
   — do not substitute your own judgment.
3. `derive-spec review list --json` — the review queue, ordered by `rank`: 0 = contradicted/unsupported,
   legacy_quirk, a suspected defect, or a dispute from the referee (refuted, wrong citation, a failed P0
   check, suspected injection — see {{invoke:derive-spec-referee}}); 1 = partially_supported or a priority
   disagreement; 2 = implementation_detail; 3 = nothing flagged. Within a rank P0 comes first. Walk it in
   order.
4. For each item, present the verdict, the support probability, the requirement, and the cited file:lines
   (open them in the code if the user wants to look). Supported + accepted stays in the pipeline;
   partially_supported and needs-edits statements go back to the drafting skill
   ({{invoke:derive-spec-draft}}) with `revise:<id>`; contradicted or rejected ones must not survive.
5. Record the user's decisions exactly as given — never mark anything on your own judgment — with
   `derive-spec review set <id> --status accepted|needs-edits|rejected --by <name> [--note "why"]`.
   A `rejected` review also flips the ledger status; the id is never reused.
   When the user also states what kind of requirement it is, add `--quality <label>`; when they say it is
   a clear-cut case worth teaching the judge, add `--example` (its requirement text then becomes one of the
   judge's examples for that label, ahead of the packaged defaults). Quirks and implementation details are
   still decisions for the user: offer to re-draft them in domain terms (`revise:<id>`) or retire them.
6. `derive-spec judge --eval --json` scores the quality question against the user's `--quality` labels
   (leave-one-out; writes nothing); `--no-examples` gives the baseline. `judge --eval --question priority`
   scores the priority question against the user's `--priority` ratings. Report them once there are labels;
   only the user decides to set `judge_priority_counts: true`.
7. **Fold duplicates.** `derive-spec fold candidates --module <m>/<fp> --json` lists statements whose cited
   code overlaps. Fold only statements that would be implemented and tested as ONE thing (same inputs,
   outputs, conditions and side effects); keep the clearest one; answer every other candidate pair with
   `keep_separate` and a reason. Always dry-run first, then submit for real with the same payload:

   ```sh
   derive-spec fold --stdin --dry-run --json <<'JSON'
   { "folds": [{"keep": "CASE-012", "fold": ["CASE-061"], "reason": "..."}],
     "keep_separate": [{"ids": ["CASE-012", "CASE-070"], "reason": "..."}] }
   JSON
   ```

   A folded statement is retired with a pointer to the kept one; its gaps and suspected defects move to the
   kept statement's plan. `E_FOLD_NO_OVERLAP` means the two do not cite the same code: do not fold them.
8. Finish with the judge verdict, quality and priority totals, the folds made, and the remaining queue
   depth.

Hard rules: the judge is local and advisory — the human decides; never edit statement JSON by hand; a
rejected id stays retired forever (draft a fresh statement instead).