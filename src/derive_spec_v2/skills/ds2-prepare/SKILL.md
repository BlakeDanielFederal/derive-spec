---
name: ds2-prepare
description: Prepare a drafted ds2 run for porting — per gate-passed change, the parity scenarios, seed, acceptance entries and test-plan ledger, the harness for the chosen interface, and the numbered implementation index. Costs nothing. Use when the user says "prepare the changes for porting", "set up parity", "write the acceptance entries", or "what gets implemented first".
allowed-tools: Bash(ds2:*), Bash(uv run ds2:*), Read
license: Apache-2.0
compatibility: Requires the ds2 CLI (uv run ds2) and, for draft/prepare/handoff, openspec 1.15.0+.
metadata:
  author: derive-spec
  version: "1.0"
---

# ds2-prepare

The seventh stage, zero runner calls. `ds2 parity prepare` turns each gate-passed change
into something a port can be checked against: `parity/scenarios.json` (one scenario per
rule: act = WHEN, expected = THEN), `parity/seed.sql`, `tests/acceptance.md`,
`tests/test-plan.md` (the test-first ledger), and the run's `openspec/INDEX.md` — the
order to implement in, setup/scaffolding first.

## When to use

- After `ds2-draft`, when at least one change passed its gate.
- Again after a redraft (prepare keeps filled ledger cells and edited adapters).

## Rules

- Call ds2 as `ds2` (or `uv run ds2` in the ds2 checkout) with `--json`; exit 0
  continue, 1 show the findings and ask, 2 stop and report the setup error.
- Everything here is written by `ds2 parity prepare`. The acceptance entries and test
  plans are read, never edited by this skill; adapter code goes through `ds2-adapters`.

## Preconditions

- `ds2 status --json`: `propose` done with at least one change `gate-passed`.

## Steps

1. The interface. Read `<run>/openspec/config.yaml`:
   - `parity.interface` declared: use it, pass no flag.
   - none declared and the run has an acts store (`ds2 status <run> --json` has an
     `acts` block — `ds2 acts status` lists every rule even without one, so it cannot
     tell): ds2 picks `http`; pass no flag.
   - none declared and no acts: ask in a popup — `state` (compare database state after
     each action) or `http` (compare HTTP responses, and state when read) — and pass
     `--interface <choice>`.
   Never pass an `--interface` that contradicts a declared one; ds2 refuses it with
   `E_CONFIG` and writes nothing. If the operator wants to change a declared interface,
   explain that the declaration in `openspec/config.yaml` is the operator's to edit.
2. The databases. If the legacy check declared `parity.legacyDatabase`, nothing to do.
   For a modernized database the port's tests may reset, ask its name and pass
   `--modern-database <name>` (names only; URLs come from `DS2_PARITY_MODERN_DB`).
3. `ds2 parity prepare <run> [--interface <choice>] [--modern-database <name>] --json`.
   Report the changes prepared, the files written and kept, and the findings.
4. `ds2 parity status <run> --json`: per change the verdicts recorded so far (none yet),
   the test-plan rows, `next` (the first change to implement) and `held` (changes with a
   current legacy contradiction, never named next). Explain `openspec/INDEX.md`'s order:
   bootstrap first, then by dependency (`analysis/depends.json` adds authored edges).
5. The adapter seams the port will need (`act.py`, `align.py`, `read_db.py`, …): list
   which are still stubs; offer `ds2-adapters` for the legacy side.

## Interpreting findings

| Code | Meaning | Do |
|---|---|---|
| `W_PARITY_HARNESS_KEPT` | a harness file was edited, so prepare kept it | nothing, unless the operator wants the newer template |
| `W_ACTS_IGNORED` | the workspace declares `state`, so drafted acts are not used | mention it; acts need `http` |
| `W_RESET_UNDECLARED` | a reset table list exists but no database is declared | step 2, or `ds2-legacy-check` declares it |
| `E_PLAN_CYCLE` | the authored dependencies form a cycle | show the cycle in `analysis/depends.json`; the operator breaks it |
| `E_TESTPLAN` | a change's `tests/test-plan.md` cannot be read as a ledger | prepare kept it unchanged; show the line |
| `W_TESTPLAN_OPEN`, `W_TESTPLAN_ORPHAN` | ledger rows not yet proven, or naming a vanished scenario | expected before porting; mention counts |
| `W_PARITY_MISSING` | no parity verdicts yet | expected: verdicts come from the port |
| `E_CONFIG` | a contradicting `--interface`, or a malformed `depends.json` | step 1; fix the file |
| `E_EXTRACT_PARTIAL` | extraction unfinished | back to `ds2-extract` |

## Pause points

- The interface choice, when nothing declares one: a popup.

## Hand-off

Next: `ds2-handoff` — exports the gate-passed changes into the target repository.
