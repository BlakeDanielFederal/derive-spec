---
name: ds2-sites
description: Check what the rule extraction missed with ds2's decision-site inventory — every branch, raise and route in the mined source that no confirmed rule cites — and triage the open sites file by file. Costs nothing. Use when the user says "check what extraction missed", "triage the decision sites", "are there uncited branches", or "check coverage before drafting".
allowed-tools: Bash(ds2:*), Bash(uv run ds2:*), Read, Edit(**/derive-spec.yaml)
license: Apache-2.0
compatibility: Requires the ds2 CLI (uv run ds2) and, for draft/prepare/handoff, openspec 1.15.0+.
metadata:
  author: derive-spec
  version: "1.0"
---

# ds2-sites

The third stage: a zero-call coverage check. ds2 finds the decision points in the mined
files and marks those a confirmed rule cites; what remains is either plumbing (not a
business rule) or a rule the extraction missed. The operator says which, file by file.

## When to use

- After `ds2-extract`, before drafting.
- Again after a re-extraction, or when `ds2 status --json` shows open sites.

## Rules

- Call ds2 as `ds2` (or `uv run ds2` in the ds2 checkout) with `--json`; exit 0
  continue, 1 show the findings and ask, 2 stop and report the setup error.
- Answers are recorded only with `ds2 sites set`. The one file this skill may edit is
  `derive-spec.yaml` (its `sites.patterns` list), after showing the change and getting
  a yes.
- ds2 has no command to add a rule to an existing run: a missed rule stays an open site
  and is reported as a coverage gap. Do not offer a second run as a fix.

## Preconditions

- `ds2 status --json` shows `extract` done (a partial catalog is refused with
  `E_EXTRACT_PARTIAL`).
- The legacy tree is the one the run read (`E_SITES_SOURCE_CHANGED` otherwise).

## Steps

1. `ds2 sites build <run> --json` — the inventory, written to the run's analysis.
   Report `sites` and `uninventoried` from it; the cited and open counts come from the
   status call next.
2. `ds2 sites status <run> --all --json`. Report `cited`, `open` and `not-a-rule`.
   Group `openSites` by file (`files` gives the open count per file). Read a file's open sites with Read when the text alone does
   not say what the decision is.
3. One popup per file, up to four sites per question set:
   - "not a rule" — plumbing, framework glue, logging, error formatting. A whole file
     of plumbing is one answer: `ds2 sites set <run> <file> not-a-rule --note "<why>"`.
     A range is `<file>:<first>-<last>`; one site is its id.
   - "a missed rule" — leave it open; collect it for the hand-off report.
   - "skip for now" — leave it open.
   A note is required for `not-a-rule`; ask for it in the same popup flow.
4. To withdraw an answer: `ds2 sites set <run> <selector> open`.
5. `W_SITES_UNINVENTORIED` lists mined files no site finder covers (a language ds2 has
   no finder for). Offer `sites.patterns` entries — each a `kind` (branch | raise |
   route | write), a `glob` and a `regex` — show them, add them to `derive-spec.yaml`
   on a yes, then run `ds2 sites build <run> --json` again. `write` sites (database
   writes) exist only through such patterns.
6. `ds2 sites status <run> --json` again and report: open sites left, and the ones the
   operator called missed rules, by file and line.

## Interpreting findings

| Code | Meaning | Do |
|---|---|---|
| `W_SITES_OPEN` | sites neither cited nor marked not-a-rule | the triage above |
| `W_SITES_STALE_SELECTOR` | a not-a-rule answer covers no site any more (the inventory changed) | show it; withdraw it with `open` if the operator agrees |
| `W_SITES_UNINVENTORIED` | mined files with no site finder | offer `sites.patterns` (step 5) |
| `E_SITES_SOURCE_CHANGED` | the legacy tree changed since the run read it | stop; the line numbers would not match the citations |
| `E_SITES_VOCAB` | a disposition other than `not-a-rule` or `open` | use one of the two |
| `E_EXTRACT_PARTIAL` | the extraction has not finished | back to `ds2-extract` |

## Pause points

- Every not-a-rule answer comes from the operator in a popup; never mark a site on
  your own reading.
- Before editing `derive-spec.yaml`: show the lines and ask.

## Hand-off

Next: `ds2-legacy-check` — runs each rule against the running legacy app. When the
legacy app cannot be run, skip it and go to `ds2-review`.
