---
name: ds2-tracker
description: Track extraction coverage across every ds2 run of one legacy estate — features defined in tracker.toml, a seven-rung ladder from discovered to verified, legacy evidence and decision-site columns, live runs, stalls — and watch long runs. Costs nothing. Use when the user says "how much of the estate is covered", "set up the tracker", "watch the run", or "is the run stalled".
allowed-tools: Bash(ds2:*), Bash(uv run ds2:*), Read
license: Apache-2.0
compatibility: Requires the ds2 CLI (uv run ds2) and, for draft/prepare/handoff, openspec 1.15.0+.
metadata:
  author: derive-spec
  version: "1.0"
---

# ds2-tracker

A companion to the chain, zero runner calls. The tracker home (default
`derived-specs/tracker/`) holds one hand-edited `tracker.toml` naming the estate's
features; every run beside it is discovered and joined: which files were mined, which
rules sighted, confirmed, grouped, proposed and verified, which rules legacy witnessed,
and which decision sites are still open.

## When to use

- To see coverage across several runs of one estate.
- During a long extraction, to watch progress and catch a stall.

## Rules

- Call ds2 as `ds2` (or `uv run ds2` in the ds2 checkout) with `--json`; exit 0
  continue, 1 show the findings and ask, 2 stop and report the setup error.
- `tracker.toml` is the operator's file: show a proposed edit and let the operator make
  it. Everything else in the home is written by ds2.
- A second estate needs its own `--home`.

## Preconditions

- At least one run beside the tracker home, for anything but `ds2 tracker init`.

## Steps

1. No home yet: `ds2 tracker init <source> [--home <dir>] --json` writes a starter
   `tracker.toml`, one feature per top-level source directory. Read it with the
   operator; features are theirs to name.
2. `ds2 tracker build [--home <dir>] --json` writes `STATUS.md`, `tracker.json` and one
   page per feature. Read `STATUS.md` back: the feature table (the rungs, Rules, Calls,
   Decided, Parity, Witnessed, Sites), live runs, and anomalies.
3. `ds2 tracker health [--home <dir>] --json` for the lint alone.
4. Watching: `ds2 tracker watch --until-done [--home <dir>]` refreshes the views as runs
   write and exits when every included run is done or failed; offer to run it in a
   separate terminal during `ds2-extract` (`--interval`, `--stall-minutes` tune it;
   `--once` is one pass).

## Interpreting findings

| Code | Meaning | Do |
|---|---|---|
| `W_TRACKER_RUN_STALLED` | a run's stages are not done and nothing was written for a while | check the run (`ds2-status`); resume it if the runner stopped |
| `W_TRACKER_RUN_SKIPPED` | a discovered run was skipped (another system, unreadable state) | name the run and why |
| `W_TRACKER_STALE_RETIRED` | a `[[retired]]` entry names a run that no longer exists | offer the `tracker.toml` edit |
| `W_TRACKER_STALE_SELECTION`, `W_TRACKER_STALE_EXCLUSION` | a feature selection or an exclusion matches no inventory item | offer the edit |
| `W_TRACKER_UNASSIGNED` | an inventory item belongs to no feature | offer a feature selection for it |
| `W_TRACKER_SIGNOFF_STALE` | a feature was signed off before the newest run touching it | ask whether the sign-off still holds |
| `E_CONFIG` | `tracker.toml` is malformed | show the line |

## Pause points

- Edits to `tracker.toml`: proposed, never made without the operator.

## Hand-off

Back to the stage the operator was in; `ds2-status` names it for a given run.
