---
name: ds2-status
description: Say where a ds2 run stands — each stage, the rules, changes, legacy evidence and decision sites, what it cost by template, what its findings mean — and which ds2 skill continues it. Use when the user says "where is my derive-spec run", "what's the status of the run", "what should I do next with ds2", or "explain these ds2 findings".
allowed-tools: Bash(ds2:*), Bash(uv run ds2:*), Read
license: Apache-2.0
compatibility: Requires the ds2 CLI (uv run ds2) and, for draft/prepare/handoff, openspec 1.15.0+.
metadata:
  author: derive-spec
  version: "1.0"
---

# ds2-status

A companion to the chain, and its map: there is no front-door skill, so this one reads a
run's state and names the stage skill that continues it. It only reads.

## When to use

- "Where am I?" at any point.
- To explain findings from any ds2 command.

## Rules

- Call ds2 as `ds2` (or `uv run ds2` in the ds2 checkout) with `--json`. `ds2 status`
  exits 2 when a store cannot be read; report that store, never treat it as empty.

## Preconditions

- A run directory (argument, or `output_dir` in `derive-spec.yaml`).

## Steps

1. `ds2 status <run> --json`. Read `stages` (extract, group, propose: pending | running
   | done | failed), `changes[]` (id, status), `progress` (a live extraction's phase and
   counts), `costByTemplate` (calls, repairs, replays and `costUsd` per template, with
   its `phase`), `acts` and `sites` (present only when the run has them), `next` (the
   runnable next ds2 command), and the findings. `next` knows only the three pipeline
   stages: right after grouping it suggests `ds2 propose`, while the chain puts the
   sites, the legacy check and the packet first. The table in step 4 decides.
2. `ds2 report <run>` for the full picture: extraction counts and gaps, groups, the gate
   table, out-of-scope groups, decision sites, legacy evidence, budgets.
3. Explain the findings grouped by code, in plain words (each code's meaning is in
   the skill that handles it).
4. Name the skill that continues the run. Read the table from the top; the first row
   that matches wins.

   | The run | Continue with |
   |---|---|
   | config or environment errors (`E_CONFIG`, a missing runner or openspec) | `ds2-setup` |
   | handed off (`<run>/.derive-spec/handoff.json` exists) | the target's openspec apply flow; `ds2-handoff` for `ds2 handoff check` |
   | no state, or `extract` / `group` not done | `ds2-extract` |
   | `propose` done, and a change gate-failed or answers changed after drafting (`W_CARRY_AFTER_PROPOSE`, or the operator says so) | `ds2-draft` |
   | `propose` done, a gate-passed change without `tests/acceptance.md` and `parity/scenarios.json` under `<run>/openspec/changes/<id>/` | `ds2-prepare` |
   | `propose` done and prepared | `ds2-handoff` |
   | no `sites` block | `ds2-sites` |
   | open sites the operator has not seen | `ds2-sites` |
   | no `acts` block, legacy runnable, check not declined | `ds2-legacy-check` |
   | flagged rules unanswered (`ds2 packet status <run> --json`) | `ds2-review` |
   | anything else before drafting | `ds2-draft` |

   A run made by `ds2 run` was drafted before any review: it lands on the `propose done`
   rows; offer the sites, the legacy check and the packet as optional, each answer then
   costing a redraft of its group. Say which skill and why in one line; offer to run it.

## Interpreting findings

| Code | Meaning | Do |
|---|---|---|
| `W_CATALOG_FOLDED_CONFIRMED` | merged rules still listed as confirmed (an older run) | mention; nothing to do |
| `E_EXTRACT_PARTIAL` | the catalog is a checkpoint; extraction is unfinished or running | `ds2-extract` resumes it |
| `E_CONFIG` | a store or the config cannot be read | name the file |
| `W_SITES_OPEN` | decision sites nobody triaged | `ds2-sites` |
| `W_LEGACY_CONTRADICTS` | legacy contradicts a rule | `ds2-legacy-check` step 7 |
| `W_EVIDENCE_STALE`, `W_EVIDENCE_MISSING` | the legacy check is out of date or incomplete | `ds2-legacy-check` |
| `W_PACKET_OPEN` | flagged rules unanswered | `ds2-review` |
| `E_GATE_FAILED` | a change failed its gate | `ds2-draft` |

## Pause points

- None: this skill reads only. The skill it names asks before anything paid or
  irreversible.

## Hand-off

The skill the table names: `ds2-setup`, `ds2-extract`, `ds2-sites`, `ds2-legacy-check`,
`ds2-review`, `ds2-draft`, `ds2-prepare` or `ds2-handoff`.
