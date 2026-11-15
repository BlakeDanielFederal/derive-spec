---
name: ds2-draft
description: Draft the openspec change proposals for a ds2 run — one change per capability group, gated by openspec's strict validation — after reporting what is still unanswered; also repairs a failed gate and redrafts a group whose answers changed. Use when the user says "draft the proposals", "write the openspec changes", "redraft the auth group", or "fix the failed change".
allowed-tools: Bash(ds2:*), Bash(uv run ds2:*), Read
license: Apache-2.0
compatibility: Requires the ds2 CLI (uv run ds2) and, for draft/prepare/handoff, openspec 1.15.0+.
metadata:
  author: derive-spec
  version: "1.0"
---

# ds2-draft

The sixth stage, paid: `ds2 propose` drafts proposal, specs, design and tasks for every
group (the setup/scaffolding group first), each validated with `openspec validate
--strict` and its capability coverage. The packet's answers shape the draft.

## When to use

- After `ds2-review`, for the first draft.
- When a change failed its gate.
- When an answer changed after its group was drafted.

## Rules

- Call ds2 as `ds2` (or `uv run ds2` in the ds2 checkout) with `--json`; exit 0
  continue, 1 show the findings and ask, 2 stop and report the setup error.
- The drafts are written by ds2 only. Read them; never edit a run's drafted change — a
  correction is an answer (`ds2-review`) and a redraft.

## Preconditions

- `ds2 status --json`: `extract` and `group` done. openspec on PATH (`ds2 doctor`).

## Steps

1. What is still open. Before the first draft, gather and report:
   - open decision sites: `ds2 sites status <run> --json` (`open`), when the run has an
     inventory;
   - contradictions with no answer: in `ds2 packet items <run> --json`, items whose
     `evidence.legacy` is `contradicts` and whose `disposition` is null (a contradicted
     rule always needs a call, so it is an item even when nothing else flagged it);
   - unanswered flagged rules: items with `needsCall` true and no `disposition`.
   If the payload's `scope` is not `all groups`, `packet.group` in `derive-spec.yaml`
   narrows it: say so, since the counts then cover one group only.
   Ask whether to draft anyway or go back (`ds2-sites`, `ds2-legacy-check`,
   `ds2-review`). Unanswered rules are drafted as extracted; answering later costs a
   redraft of that group.
2. Name the price: the run's `runner` and `model` (from `ds2 status --json`) and a
   sibling run's `costByTemplate` cost for phase `propose` (or "no comparable run"); ask
   before going on.
3. Draft: `ds2 propose <run> --resume --json`. The payload lists each change with its
   gate status; `outOfScope` lists groups whose every rule was skipped (no change).
4. A failed gate (`E_GATE_FAILED`): show the issues from the payload, then, after asking,
   `ds2 propose <run> --only <slug> --resume --json` repairs that change. A slug is the
   group's slug (the change id without `derive-`).
5. A redraft — a group whose answers changed after its change was drafted (named by
   `W_CARRY_AFTER_PROPOSE`, or by `ds2-review`): after asking,
   `ds2 propose <run> --only <slug> --redraft --json`. It deletes that change and drafts
   it again; calls whose inputs did not change replay from the journal for free.
6. Read back: `ds2 status --json` (`changes[]` with `status`) and `ds2 report <run>`
   (gate table, out of scope, open findings). Offer to open a change's files under
   `<run>/openspec/changes/<change-id>/`.

## Interpreting findings

| Code | Meaning | Do |
|---|---|---|
| `W_PACKET_OPEN` | flagged rules were drafted with no answer | step 1 already asked; mention the count |
| `E_GATE_FAILED` | a change failed strict validation or coverage after its repairs | step 4 |
| `W_CARRY_AFTER_PROPOSE` | carried answers arrived after drafting | step 5 for the named groups |
| `E_HANDOFF_FROZEN` | the run was handed off; its changes now live in the target | no redraft; the implementer corrects them in the target through openspec's apply flow — this skill only reports it |
| `E_EXTRACT_PARTIAL` | extraction unfinished | back to `ds2-extract` |
| `E_CONFIG` | grouping failed, an unknown `--only`, or `--redraft` without a typed `--only` | name the cause; pick a slug from `ds2 status --json` |
| `E_OPENSPEC_MISSING` | no openspec CLI | `ds2-setup` |
| `E_RUNNER_UNAVAILABLE`, `E_RUNNER_TIMEOUT` | the runner stopped answering | wait, then ask and continue: `ds2 propose <run> --resume --json` (with `--only <slug>` when one change was being repaired); not `ds2 resume`, which drafts every group |
| `W_BUDGET_TRUNCATED` | a budget stopped drafting | raise it, ask, and continue as above |

## Pause points

- Before `ds2 propose` — a first draft, a continuation, a repair or a redraft: runner,
  model, cost, and a yes.
- Before the first draft: the open sites, contradictions and unanswered items, and a yes.

## Hand-off

Next: `ds2-prepare` — acceptance entries, scenarios and a test plan for every
gate-passed change. A group whose answers change later comes back here for a redraft.
