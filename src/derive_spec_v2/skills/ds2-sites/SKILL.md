---
name: ds2-sites
description: Check what the rule extraction missed with ds2's decision-site inventory — every branch, raise and route in the mined source (parsed for Java, C#, Go, JS/TS, Ruby and Python) that no confirmed rule cites — and triage the open sites file by file. Costs nothing. Use when the user says "check what extraction missed", "triage the decision sites", "are there uncited branches", or "check coverage before drafting".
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

1. `ds2 sites parsers <run> --json` — which finder each language the run mined gets.
   Java, C#, Go, JavaScript, TypeScript and Ruby are parsed by tree-sitter with no
   install; Python by its own syntax tree; COBOL by line patterns. When it reports
   `W_SITES_PARSER_MISSING` (C, C++ or Kotlin files without their grammar), ask in one
   question whether to install: name each language, its file count, the package and
   version, and the `interpreter` path from the payload (that environment is the one
   that changes). Only on a yes run `ds2 sites parsers install <run> --json`. On a no,
   or on `W_SITES_PARSER_INSTALL_FAILED`, go on: those files fall back to no finder,
   and the hand-off names them.
2. `ds2 sites build <run> --json` — the inventory, written to the run's analysis.
   Report `sites`, `uninventoried` and the `parsers` it used; the cited and open counts
   come from the status call next.
3. `ds2 sites status <run> --all --json`. Report `cited`, `open` and `not-a-rule`.
   Group `openSites` by file (`files` gives the open count per file). Read a file's open sites with Read when the text alone does
   not say what the decision is.
4. One round of questions per file, up to four sites at a time:
   - "not a rule" — plumbing, framework glue, logging, error formatting. A whole file
     of plumbing is one answer: `ds2 sites set <run> <file> not-a-rule --note "<why>"`.
     A range is `<file>:<first>-<last>`; one site is its id.
   - "a missed rule" — leave it open; collect it for the hand-off report.
   - "skip for now" — leave it open.
   A note is required for `not-a-rule`; ask for it in the same round.
5. To withdraw an answer: `ds2 sites set <run> <selector> open`.
6. `W_SITES_UNINVENTORIED` lists mined files no site finder covers (a language ds2 has
   no finder for). Offer `sites.patterns` entries — each a `kind` (branch | raise |
   route | write), a `glob` and a `regex` — show them, add them to `derive-spec.yaml`
   on a yes, then run `ds2 sites build <run> --json` again. `write` sites (database
   writes) exist only through such patterns.
7. `ds2 sites status <run> --json` again and report: open sites left, the ones the
   operator called missed rules, by file and line, and the languages that had no
   parser.

## Interpreting findings

| Code | Meaning | Do |
|---|---|---|
| `W_SITES_OPEN` | sites neither cited nor marked not-a-rule | the triage above |
| `W_SITES_STALE_SELECTOR` | a not-a-rule answer covers no site any more (the inventory changed) | show it; withdraw it with `open` if the operator agrees |
| `W_SITES_UNINVENTORIED` | mined files with no site finder | offer `sites.patterns` (step 5) |
| `W_SITES_PARSER_MISSING` | C, C++ or Kotlin files whose grammar is not installed | the install question (step 1) |
| `W_SITES_PARSER_INSTALL_FAILED` | the grammar package could not be installed (no network, no `uv` or pip) | report it; build anyway — those files have no finder |
| `W_SITES_PARSER_UNUSABLE` | a grammar is installed but will not load | report it; that language's files fell back |
| `W_SITES_PARSE_PARTIAL` | parsed files with regions the grammar could not read; past half a file, it fell back | name the files and line ranges; a `sites.patterns` entry can cover a fallen-back file |
| `W_SITES_FINDER_CHANGED` | a language's finder or grammar version differs from the last inventory's | say why the counts moved; withdraw stale answers it leaves (`W_SITES_STALE_SELECTOR`) |
| `E_SITES_SOURCE_CHANGED` | the legacy tree changed since the run read it | stop; the line numbers would not match the citations |
| `E_SITES_VOCAB` | a disposition other than `not-a-rule` or `open` | use one of the two |
| `E_EXTRACT_PARTIAL` | the extraction has not finished | back to `ds2-extract` |

## Pause points

- Before `ds2 sites parsers install`: ask, naming the languages, packages and the
  interpreter it changes.
- Every not-a-rule answer comes from the operator; ask, and never mark a site on
  your own reading.
- Before editing `derive-spec.yaml`: show the lines and ask.

## Hand-off

Next: `ds2-legacy-check` — runs each rule against the running legacy app. When the
legacy app cannot be run, skip it and go to `ds2-review`.
