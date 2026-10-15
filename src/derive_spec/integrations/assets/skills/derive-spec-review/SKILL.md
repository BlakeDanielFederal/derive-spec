---
name: derive-spec-review
description: Run the local Ollama judge over verified statements, present verdicts and the review queue to the human, and record their accept / needs-edits / rejected decisions. Use when the user asks to judge, review, or check whether the extracted specs match the code.
license: Apache-2.0
compatibility: Requires the derive-spec CLI on PATH, a source root configured, and Ollama 0.35+ serving the `nimble` System One model locally.
allowed-tools: Bash(derive-spec:*)
metadata:
  author: derive-spec
  version: "1.0"
---

# derive-spec-review

The verifier proves the citations are real; the judge decides whether the cited code actually supports the
claim. You drive the loop: judge, present, and record the human's decisions. The judge is a local model —
never draft verdicts yourself.

## Workflow

1. `derive-spec judge --dry-run --json` — list what would be judged (id, module/fp, title) without asking
   the model. Confirm the batch with the user before running it.
2. `derive-spec judge --json` — one System One request per statement (two questions each): a `verdict`
   (supported / partially_supported / unsupported / contradicted) and a `support` probability. If the CLI
   errors with "cannot reach the Ollama judge", stop and tell the user to start Ollama and pull the model
   (`ollama serve`, `ollama pull nimble`) — do not substitute your own judgment.
3. `derive-spec review list --json` — the review queue. `high` priority items are judged-but-unsupported
   (or contradicted) statements; walk through those first, then the unjudged leftovers.
4. For each item, present the verdict, the support probability, the requirement, and the cited file:lines
   (open them in the code if the user wants to look). Supported + accepted stays in the pipeline;
   partially_supported and needs-edits statements go back to the drafting skill
   ({{invoke:derive-spec-draft}}) with `revise:<id>`; contradicted or rejected ones must not survive.
5. Record the user's decisions exactly as given — never mark anything on your own judgment — with
   `derive-spec review set <id> --status accepted|needs-edits|rejected --by <name> [--note "why"]`.
   A `rejected` review also flips the ledger status; the id is never reused.
6. Finish with the judge verdict totals and the remaining queue depth.

Hard rules: the judge is local and advisory — the human decides; never edit statement JSON by hand; a
rejected id stays retired forever (draft a fresh statement instead).