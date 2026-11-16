---
name: ds2-legacy-check
description: Check the extracted rules against the running legacy application with ds2 — draft one HTTP act per rule, run the generated harness against legacy, record the evidence, and sort every contradiction into a wrong act, a wrong rule or a legacy bug before anything is drafted. Use when the user says "check the rules against legacy", "run the legacy check", "do the rules hold on the real app", or "run the acts against legacy".
allowed-tools: Bash(ds2:*), Bash(uv run ds2:*), Read, Bash(python .derive-spec/parity/harness.py:*), Bash(python3 .derive-spec/parity/harness.py:*)
license: Apache-2.0
compatibility: Requires the ds2 CLI (uv run ds2) and, for draft/prepare/handoff, openspec 1.15.0+.
metadata:
  author: derive-spec
  version: "1.0"
---

# ds2-legacy-check

The fourth stage, optional: it needs the legacy application running. Each confirmed rule
gets an act — HTTP steps whose expectations are the rule's THEN — drafted by the runner
(paid) and run by the generated harness against legacy (free). A rule legacy contradicts
is answered here, so the answer shapes the draft.

## When to use

- After `ds2-sites`, when the legacy app can be started locally against a database ds2
  may reset.
- Again after an act was fixed, to re-run it.

Skip it (go to `ds2-review`) when legacy cannot run; say that the rules then go to
drafting unchecked.

## Rules

- Call ds2 as `ds2` (or `uv run ds2` in the ds2 checkout) with `--json`; exit 0
  continue, 1 show the findings and ask, 2 stop and report the setup error.
- Evidence is recorded only through `ds2 acts record`, answers only through
  `ds2 packet set`. Adapter code is written by `ds2-adapters`, never by this skill.
- The harness takes three environment variables from the shell that started the agent, where the operator sets them: `DS2_PARITY_LEGACY_URL` (the running legacy app),
  `DS2_PARITY_LEGACY_DB` (the database URL the reset uses) and, for mutants,
  `DS2_PARITY_LEGACY_SRC` (a copy of the legacy source the app serves). Never read,
  print or write their values; when the harness reports one missing, name the variable
  and where to set it.

## Preconditions

- `ds2 status --json`: `extract` and `group` done.
- The legacy app is running; the operator confirms it in the first question.

## Steps

1. `ds2 acts status <run> --json`. When every rule already has an act and nothing about
   the rules changed, skip to step 5.
2. The database to reset. Read `<run>/openspec/config.yaml`; `parity.legacyDatabase`
   names the database the generated reset may truncate. When none is declared, ask for
   its name (the name only, never a URL); it is passed below with `--legacy-database`.
3. Name the price: runner, model, and a sibling run's `costByTemplate` cost for phase
   `acts` (or "no comparable run"); ask before going on.
4. `ds2 acts draft <run> --legacy-database <name> --json`. Report drafted, hand and
   rejected acts and the reset table list from the payload and findings.
   - `W_ACT_HAND`: the runner could not express the rule as HTTP steps; hand those keys
     to `ds2-adapters`, which writes a `perform` override in `act.py`.
   - `W_RESET_MISSING` or `W_RESET_UNDECLARED`: no generated reset; `ds2-adapters`
     helps write `align.py`, or the operator resets the database by hand between runs.
5. The harness run. Ask, naming the declared legacy database — the reset
   truncates and re-seeds it before every act — and the number of acts; go on only on a
   yes. Then, from the run directory (`cd <run>`):
   `python .derive-spec/parity/harness.py analysis/legacy-check --legacy-only | ds2 acts record --stdin .`
   (use `python3` where `python` is missing). The harness exits 2 with nothing on stdout
   on a setup error (an unfilled seam, a missing variable, legacy not reachable): relay
   its message, fix the cause, ask again before the next run.
6. `ds2 acts status <run> --json`: per rule `legacy` is holds, contradicts, unchecked or
   broken. Report the totals.
7. Every contradiction gets an answer. Show the rule (`ds2 packet items <run> --json`
   lists every contradicted rule as an item, labelled "legacy contradicts this rule",
   with its Given/When/Then; if its `scope` is not `all groups`, `packet.group` in
   `derive-spec.yaml` narrows it — say so), its act (`analysis/acts.json`) and the
   harness's reason, then ask, up to four rules at a time:
   - "the act is wrong" — `ds2-adapters` writes an override for that key; run the
     harness again (step 5, with its confirmation) and record.
   - "the rule is wrong; legacy is right" —
     `ds2 packet set <run> <key> not-sure --note "legacy: <what legacy did>"`. The draft
     carries it as an open question; the implementer corrects the requirement in the
     target.
   - "legacy has a bug the port fixes" —
     `ds2 packet set <run> <key> change --note "<what the port does instead>"`.
   A `broken` result (a capture found no value) is always the act's fault: treat it as
   "the act is wrong". `unchecked` means the act has no expectation to check; mention it.
8. Offer the two guards, each in its own question and each a separate harness run with the same
   confirmation as step 5:
   - `--coverage` (needs `trace.py` from `ds2-adapters`): did the act execute its rule's
     cited lines?
   - `--mutants` (needs `DS2_PARITY_LEGACY_SRC` and `mutate.py` from `ds2-adapters`):
     the harness changes the cited line in the copy, reloads legacy, acts again, then
     restores the file and verifies it.
   Each pipes into `ds2 acts record --stdin .` like step 5.
9. Report: holds / contradicts / unchecked / broken, the answers recorded, and what the
   guards found.

## Interpreting findings

| Code | Meaning | Do |
|---|---|---|
| `W_LEGACY_CONTRADICTS` | legacy's outcome contradicts an expectation drafted from the rule's THEN | step 7 |
| `W_ACT_BROKEN` | an act could not run to its end on legacy | the act is wrong: `ds2-adapters` |
| `W_ACT_HAND` | the rule needs a hand-written act | `ds2-adapters` |
| `W_ACT_REJECTED` | a drafted act failed a mechanical check and was not stored | list the rules; they have no act |
| `W_ACT_MISSING` | a rule has no act (reply omitted it, repairs ran out, or a budget) | re-run `ds2 acts draft` after asking, or leave it |
| `W_ACT_MUTANT_DROPPED` | a drafted mutation did not match the cited source | the act still runs; no mutant for it |
| `W_ACT_UNREACHED` | the act executed none of its rule's cited lines | the act tests something else: fix it |
| `W_ACT_SURVIVED` | mutating the cited line did not change the outcome | the act does not pin the rule: fix it |
| `W_RESET_TABLE_DROPPED` | a drafted reset table was dropped | mention it; the reset covers the rest |
| `W_RESET_MISSING`, `W_RESET_UNDECLARED` | no generated reset | step 4 |
| `W_EVIDENCE_STALE` | evidence for an act or rule that changed since | run the harness again |
| `W_EVIDENCE_MISSING` | rules with an act have no current evidence | run the harness |
| `E_ACTS_VOCAB` | the evidence input was not evidence — most often empty, because the harness exited 2 on a setup error | relay the harness's own message (step 5) and fix its cause |
| `E_ACTS_UNKNOWN` | the evidence named a rule this run does not have | the harness ran another run's set; stop |
| `E_EXTRACT_PARTIAL` | extraction unfinished | back to `ds2-extract` |

## Pause points

- Before `ds2 acts draft`: runner, model, cost, and a yes.
- Before every run of `harness.py`: ask, naming the database it truncates and the
  number of acts.
- Every contradiction is answered by the operator; ask, never decide it yourself.

## Hand-off

Next: `ds2-review` — the remaining flagged rules, with this stage's evidence shown
beside each.
