---
name: ds2-adapters
description: Fill in the parity harness's adapter files for a ds2 run — the seams the operator owns (act overrides for hand or wrong acts, the database reset, state reads, coverage tracing, the mutant reload). Called from the legacy check and prepare. Use when the user says "write the act override", "fill in the adapters", "set up coverage tracing", or "write the reload adapter".
allowed-tools: Bash(ds2:*), Bash(uv run ds2:*), Read, Write(**/.derive-spec/parity/adapters/**), Edit(**/.derive-spec/parity/adapters/**)
license: Apache-2.0
compatibility: Requires the ds2 CLI (uv run ds2) and, for draft/prepare/handoff, openspec 1.15.0+.
metadata:
  author: derive-spec
  version: "1.0"
---

# ds2-adapters

A companion to the chain. The harness ds2 generates is fixed; what it cannot know — how
to drive a rule the runner could not express as HTTP steps, how to reset a database,
how to trace legacy — lives in small adapter files under
`<run>/.derive-spec/parity/adapters/`. They belong to the operator: ds2 writes stubs
once and never overwrites an edited copy. This skill drafts them with the operator.

## When to use

- `ds2-legacy-check` found a hand act (`W_ACT_HAND`), a wrong act, a missing reset, or
  wants `--coverage` / `--mutants`.
- `ds2-prepare` reports unfilled seams before a parity run.

## Rules

- The only files this skill writes are under `<run>/.derive-spec/parity/adapters/`, and
  never one that `.derive-spec/parity/generated.json` lists (ds2 generated it, for
  example the reset `align.py`; ds2 regenerates it). Show every change as a diff and
  write it only on a yes.
- Never put a credential in an adapter: connection details come from the environment
  at run time (`DS2_PARITY_LEGACY_DB`, `DS2_PARITY_MODERN_DB`, or the operator's own
  variables). Never read, print or write their values.
- Call ds2 as `ds2` (or `uv run ds2` in the ds2 checkout) with `--json`.

## Preconditions

- The run has the generated harness and its adapter stubs under
  `<run>/.derive-spec/parity/` (written by `ds2 acts draft` or `ds2 parity prepare`).

## Steps

1. Read the stub's docstring before writing: it is the contract the harness calls.
   Read `generated.json` and leave the files it lists alone.
2. Pick the seam the caller needs:

   | Need | File | What to write |
   |---|---|---|
   | a hand act, or a drafted act that is wrong | `act.py` | add the key to `OVERRIDES` and handle it in `perform(client, side, scenario)`: `client.call(method, path, json=…, headers=…)` returns `(status, body)`; return the responses the rule is about |
   | the database reset, when ds2 generated none | `align.py` | `align(side, seed_sql)`: clear the seeded objects, apply `seed_sql`, reset id sequences — for the declared database only |
   | an act that reads `state.*` | `read_db.py` | `read(side, seed_sql)` → `{object: [row dicts ordered by key]}` |
   | `--coverage` | `trace.py` | `start(side, scenario)` / `stop(side, scenario)` → `{file: [executed lines]}`, paths relative to the legacy root, only lines run between the two calls |
   | `--mutants` | `mutate.py` | `reload(side)`: make legacy serve the copy under `DS2_PARITY_LEGACY_SRC` and return once it answers |
   | a difference that is not one | `normalize.py` / `checks.py` / `deliberate.py` | `VOLATILE_KEYS`, `CHECKS`, `DIFFS` — only when the operator decides it |

3. For an act: read the rule (`ds2 packet items <run> --json`, or the acceptance entry
   of its change), the drafted act in `<run>/analysis/acts.json`, and the harness's
   reason for the failure. Draft the smallest `perform` branch that drives what the
   rule's WHEN says and returns what its THEN is about. Ask before writing.
4. For `trace.py` and `mutate.py`: ask how legacy runs (a process, a container, an
   auto-reloader) before drafting; the operator owns that knowledge.
5. Hand back to the calling skill, which runs the harness again after its own
   confirmation.

## Interpreting findings

| Code | Meaning | Do |
|---|---|---|
| `W_ACT_HAND` | the rule needs a hand act | an `act.py` override |
| `W_ACT_BROKEN`, `W_LEGACY_CONTRADICTS` with a wrong act | the drafted act does not drive the rule | an `act.py` override for that key |
| `W_RESET_MISSING`, `W_RESET_UNDECLARED` | no generated reset | `align.py`, or the operator resets by hand |
| `W_PARITY_HARNESS_KEPT` | a harness file was edited, so ds2 kept it | nothing; adapters are expected to be edited |

## Pause points

- Every adapter change: the diff, then ask.
- How legacy is started and reloaded: ask; never guess.

## Hand-off

Back to the skill that called this one — `ds2-legacy-check` or `ds2-prepare`.
