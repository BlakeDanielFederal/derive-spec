---
name: ds2-extract
description: Extract the business rules from the legacy repository and group them into capabilities with ds2 — the paid analysis that every later stage reads; stops before any proposal is drafted. Use when the user says "extract the business rules", "start the derive-spec run", "derive the rules from this repo", or "resume the extraction".
allowed-tools: Bash(ds2:*), Bash(uv run ds2:*), Read
license: Apache-2.0
compatibility: Requires the ds2 CLI (uv run ds2) and, for draft/prepare/handoff, openspec 1.15.0+.
metadata:
  author: derive-spec
  version: "1.0"
---

# ds2-extract

The second stage: `ds2 extract` mines and verifies the rule catalog, then `ds2 group`
partitions it into capability groups. The packet needs the groups, and grouping drafts
nothing, so both run here — and nothing more: every question a person answers comes
before the proposals are drafted.

## When to use

- After `ds2-setup`, to start a run.
- When a run stopped (an outage, a budget, a closed laptop) during extraction or grouping.

## Rules

- Call ds2 as `ds2` (or `uv run ds2` in the ds2 checkout) with `--json`; exit 0
  continue, 1 show the findings and ask, 2 stop and report the setup error.
- Never run `ds2 propose`, `ds2 run` or `ds2 resume` here: drafting waits for the review
  stages, and `ds2 resume` (which the CLI's own messages suggest after an outage)
  continues every remaining stage, drafting included. Continue the stage that stopped
  instead.
- Every change to the run goes through a ds2 command.

## Preconditions

- `ds2 doctor --json` exits 0 (otherwise `ds2-setup` first).
- A source: the `<source>` argument or `source` in `derive-spec.yaml`.

## Steps

1. Find the run. Run `ds2 status --json` (with the run directory, or none when
   `output_dir` is set). Exit 2 with no state means a new run. Otherwise read `stages`:
   - `extract` and `group` both `done`: this stage is finished — hand off.
   - anything else: the run continues with `--resume`.
2. Name the price. The runner and model: `runner` and `model` in this run's
   `ds2 status --json`, or for a new run `runner.type` / `runner.model` in
   `derive-spec.yaml` (default claude and the CLI's own model). Look for a sibling run
   (another directory beside this run's with a `.derive-spec/state.json`) and run
   `ds2 status <sibling> --json`; sum `costUsd` over its `costByTemplate` entries whose
   `phase` is `extract` or `group`. State the runner, the model and that sum (or "no
   comparable run") and ask before going on.
3. Extract: `ds2 extract <source> --json` for a new run, or
   `ds2 extract <source> --output <run> --resume --json` to continue. The run directory
   defaults to `./derived-specs/<source-name>/` or `output_dir`.
   For a long run, offer `ds2 tracker watch --until-done` in another terminal (see
   `ds2-tracker`) or poll `ds2 status --json` and report `progress`.
4. Group: `ds2 group <run> --resume --json`.
5. Report: rules confirmed (from `ds2 status --json` and `ds2 report <run>`), groups, the
   cost spent, and any coverage gaps.

An existing run without `--resume` is refused. Starting over is `--force`, which moves
the old run into `.derive-spec/previous/<runId>/`: ask first in a popup that names the
run directory and what moves, and never issue `--force` without that confirmation. A
handed-off run refuses it (`E_HANDOFF_FROZEN`).

## Interpreting findings

| Code | Meaning | Do |
|---|---|---|
| `E_RUNNER_UNAVAILABLE`, `E_RUNNER_TIMEOUT` | the runner stopped answering (rate limit, outage); nothing was lost | wait, then ask and continue the stage that stopped — `ds2 extract <source> --output <run> --resume --json` or `ds2 group <run> --resume --json` — which replays every finished call for free; not `ds2 resume`, which would also draft |
| `E_RUNNER_FAILED` | the runner could not start | fix the runner (`ds2-setup`), then continue the stage as above |
| `E_NO_SHARDS`, `E_SHARD_CAP`, `E_SOURCE_MISSING` | the source is wrong, empty or too large | fix `source` or set `extract.module_pattern` with `ds2-setup` |
| `W_BUDGET_TRUNCATED` | a budget stopped some work; it is reported as gaps, never dropped silently | say which budget; raising it and resuming finishes the work |
| `W_SOURCE_CHANGED` | the legacy tree changed since the run started | warn: citations may drift; ask whether to continue |
| `E_EXTRACT_PARTIAL` | the catalog is a checkpoint of an unfinished extraction | continue it: `ds2 extract <source> --output <run> --resume --json` |
| `W_CATALOG_FOLDED_CONFIRMED` | merged rules are still listed as confirmed (an older run) | mention it; nothing to do |
| `W_PANEL_REKEYED` | the P0 panel's calls were re-keyed by a newer ds2 | one-time cost on resume; nothing to do |
| `W_GROUP_FALLBACK` | the grouping reply was repaired mechanically | groups are valid; mention it |
| `E_GROUP_PARTITION` | grouping could not produce a valid partition | stop; report it — drafting is refused until grouping passes |

## Pause points

- Before `ds2 extract` and `ds2 group`, a first run or a continuation: runner, model,
  the comparable cost, and a yes.
- Before `--force`: a popup naming what moves aside.

## Hand-off

Next: `ds2-sites` — checks what the extraction missed, at no cost.
