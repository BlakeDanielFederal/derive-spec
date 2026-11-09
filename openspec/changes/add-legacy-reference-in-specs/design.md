# Design

## Context

- Motivation: proposal.md, Why. Requirements: the three delta specs.
- A drafted spec is written in `propose/pipeline.py::_propose_one.draft()` from the
  runner's `{content}`; every specs write, first draft or gate repair, passes there.
  Dependency prompts re-read written artifacts from disk (`_read_dependency`):
  `DEPENDENCIES` gives specs → tasks only, so the tasks prompt (and its call key)
  embeds the spec file verbatim. A specs repair does not see its own earlier draft.
- `reset_change` + `run_propose(only=slug)` (`--redraft`) deletes one change and
  drafts it again; every call whose prompt is unchanged replays from the journal.
- openspec reads a requirement's text as its body lines up to the first header,
  skipping blank lines, fenced lines, and `**Label**: value` metadata lines when other
  text remains (`METADATA_LINE = /^\*\*[^*]+\*\*:/` in `requirement-text.ts`, present
  in the 1.14.0 and 1.15.0 releases ds2 supports). The 500-character limit and the
  SHALL/MUST check run on that text. `openspec archive` carries only a delta's
  requirement blocks (and a new spec's Purpose) into the main spec.
- `reconcile.read_requirements` compares the normalized block, heading through
  scenarios; any added line today makes the key's requirement side "changed". Entries
  already keep `Anchor:` / `Also cited:` out of their compared text (change 11, D10).
- Catalog cards carry `source`, `anchor`, `alsoCited`. On the third Flask run all 52
  cards have an anchor, 8 have other sightings, and 4 of those 8 list only their own
  citation again; `parity` drops such repeats when it writes `Also cited:`.
- Two of 57 requirements on that run carry two keys.

## Goals / Non-Goals

**Goals:**
- Every requirement ds2 drafts shows, inside its own block, where each of its keys
  lives in the legacy code.
- Zero effect on prompts, call keys, journals, and cost; existing runs can gain the
  line by a free redraft.
- The line can be added, fixed, or removed in a target without changing any key's
  classification, and a line that disagrees with the acceptance entry is reported.
- A citation-only fix to an acceptance entry is not reported as a stale spec:
  requirement text holds no citation, and the spec's line is checked by drift.

**Non-Goals:**
- Making the spec line the evidence of record: the acceptance entry stays the source
  that parity, the ledger, and the citation check read.
- Changing verdict currency: the scenario hash includes the citation, so a citation
  fix still marks the key's recorded parity verdicts stale until the harness runs again.
- The design's Rule Details line: it stays as the model drafts it (settled
  2026-11-09); the spec line carries the anchor next to the requirement.
- Checking a line's ranges against the legacy tree separately: a line that agrees
  with its entry is covered by the entry's existing `W_CITATION_UNRESOLVED` check, and
  one that disagrees is already a drift finding.

## Decisions

**D1 — One bold-labeled line per key, inside the requirement block.** Grammar:

```
**Legacy**: <KEY> — `<path>:<start>-<end>`[ in `<anchor>`][; also cited `<range>`, `<range>`]
```

One line per key, in the order of the name's keys, each followed by a blank line,
placed directly before the block's first `####` heading outside a fence (at the
block's end when it has none). Where the description runs straight into the heading
(no blank line between), each line is preceded by a blank line instead, so `strip`
restores the draft byte for byte either way. Values are the ones `parity prepare` writes into the
key's acceptance entry: the citation as the card holds it, the anchor through
`one_line(…, 160)`, other ranges through `one_line(…, 200)` with backticks stripped and
repeats of the citation dropped (duplicates too, first occurrence kept). An anchor
holding a backtick is written without its backticks. Alternatives: (a) the citation inside the
requirement sentence. Rejected: it is compared text (every citation fix becomes a
deviation) and counts toward the 500 characters. (b) A `## Legacy references` table at
the end of the spec. Rejected: archive drops sections that are not requirement blocks,
so the target's main spec would lose it, and it sits far from the requirement.
(c) An HTML comment. Rejected: invisible when rendered, which defeats the purpose.

**D2 — ds2 writes the line; prompts never see it.** `draft()` passes specs content
through `stamp(content, cards)` before writing; `_read_dependency("specs")` returns
`strip(file)`. `strip` removes each `**Legacy**:` line outside a fence and the one blank
line after it, so `strip(stamp(x)) == x` for any draft without such lines (a property
test pins it) and the tasks prompt is byte-identical to today's. `stamp` first removes
a draft's own `**Legacy**:` lines, so ds2's are the only ones. Alternatives: (a) ask
the drafting model to write the line. Rejected: the specs prompt changes, so every
specs and tasks key moves (no free backfill, a re-spend on any mid-propose resume),
and a model can mis-copy a range the catalog holds exactly. (b) Stamp once after the
gate passes. Rejected: a gate repair rewrites the spec after that point; `draft()` is
the one place every specs write passes. Known edge: a draft that already holds
`**Legacy**:` lines embeds without them, so only that draft's tasks key differs from
before.

**D3 — openspec's metadata reading carries the line.** No validator change, no gate
change: the line is skipped as metadata whenever the requirement has other text, which
every gated requirement does (SHALL/MUST is required). openspec's own REMOVED blocks
use the same shape (`**Reason**:`, `**Migration**:`). An `-m openspec` test pins it on
the real CLI with a 480-character description, so an upstream change to the metadata
rule fails the suite before it ships. Alternative: a label without bold
(`Legacy: …`). Rejected: openspec would count it as requirement text.

**D4 — The reader keeps the line out of the comparison.** `read_requirements` reads
each `**Legacy**:` line outside a fence into `Requirement.legacy` (key, ranges, anchor)
and leaves it out of `text` and `scenarios`. The grammar lives in one small module,
`spec_grammar.py`, imported by both propose (write, strip) and reconcile (read); it
imports models and textio only, so reconcile keeps its models-only rule. It also
holds the requirement-key grammar `stamp` needs (moved from reconcile, which
re-exports it), and the fence tracker moved to `textio`. Reading is tolerant of hand edits: the key is
the first evidence-key token after the label, ranges are the backticked spans that
parse as one citation under `models.rules.CITATION_RE`, the anchor is the backticked
span after ` in `. Alternative: exclude the line from comparison but not
parse it. Rejected: D5 needs the parsed ranges.

**D5 — `W_SPEC_CITATION_DRIFT`, target-side only.** In `_reconcile_change`, for every
current requirement's legacy refs: no key, or a key not among the requirement's keys,
is drift; otherwise the line's ranges are compared as a set with the key's current
entry `Citation:` plus `Also cited:` ranges (repeats and order ignored, anchor not
compared). A key with no entry is already `E_HANDOFF_KEY` and gets no drift finding.
The finding is a warning (exit 1, like every `handoff check` finding) and is not
consumed by parity, which reads only `E_HANDOFF_KEY`. Alternatives: (a) an error.
Rejected: the line is a reader's convenience; a stale one must not block a port.
(b) Fix the line during `handoff check`. Rejected: check writes nothing. (c) Check in
the run as well. Rejected: line and entry are written from the same card, so they
agree by construction; a unit test pins that instead.

**D6 — Schema text, same schema version.** The legacy-port specs instruction gains a
port-rules bullet (shape, one per key, mirrors the entry, not requirement text, update
both on a citation fix); its "Avoid in specs: internal class/function names" bullet
gains that the legacy anchor on a `**Legacy**:` line is evidence, not design; the
template shows the line between the requirement text and the first scenario. `version`
stays 2 and `SCHEMA_VERSION` stays 2: the artifact graph is unchanged, nothing reads
the version to decide behavior, and untouched target copies already upgrade through the
install record (edited ones are kept with `W_HANDOFF_KEPT`). README's list of fork
additions gains this one. Alternative: bump to 3. Rejected: it signals a graph change
that did not happen.

**D7 — Backfill is a redraft, not a new command.** `ds2 propose <run> --only <slug>
--redraft` replays every drafting call and stamps the result, provided the openspec
instructions are the same as when the run drafted (their text is in each prompt) and no
disposition was recorded since (dispositions change the steering). Otherwise the
redraft spends calls, as it does today. Handed-off runs refuse a redraft
(`E_HANDOFF_FROZEN`); their targets keep their specs, and an operator may add lines by
hand at no classification cost (D4). Alternatives: (a) `ds2 propose --stamp` editing
finished specs in place. Rejected: a second writer of gate-passed files that skips the
gate. (b) Stamp during `parity prepare`. Rejected: prepare writes evidence files after
propose closes; it does not own specs.

**D8 — Compatibility.** Additive everywhere: no prompt, template pin, journal, or
call-key change; finished runs keep their files byte-for-byte until redrafted; a target
spec without lines reads, classifies, and hashes as before; ledgers are unchanged
because scenarios are unchanged. The only new finding is `W_SPEC_CITATION_DRIFT`. One
finding goes away (D9): a target whose only finding was `W_HANDOFF_SPEC_STALE` from a
citation-only fix now checks clean (exit 0 where it was 1).

**D9 — A citation-only entry fix is not a stale spec.** When a key's requirement side
is unchanged and its entry differs from the run copy only in its `Citation:` line
(heading, Given, When, Then, and Edge cases equal after normalization; `Anchor:` and
`Also cited:` are already outside the compared text), the key stays `evidence-only`,
with its ranges checked and its tier `resolved` or `asserted` as today, but
`W_HANDOFF_SPEC_STALE` is not reported: requirement text names no legacy paths, so
nothing in it can be stale, and a `**Legacy**:` line still on the old range is reported
by D5. `read_entries` keeps each entry's compared text without its `Citation:` line
beside `text`, and `_reconcile_change` compares those two. The scenario hash still
includes the citation, so recorded verdicts for the key go stale (`W_PARITY_STALE`)
until the harness runs again. Alternatives: (a) a new classification for range-only
edits. Rejected: the class list feeds the tracker's reconciliation counts, STATUS.md,
and carry-over judgments, for no difference in what the operator does next.
(b) Silence the warning only when the spec carries a matching legacy line. Rejected: a
spec without lines (hand-written, or exported before this change) holds no citation
either, so the warning would be just as wrong there.

## Risks / Trade-offs

- [Legacy paths outlive the legacy repo in the target's main specs] → the label says
  what the line is; ranges resolve against the run's recorded `legacyCommit`
  (change 11); removing the lines later is `untouched`.
- [A reader takes the anchor as a design instruction to port the function 1:1] → the
  schema instruction calls it evidence; requirement text still names no internals.
- [An upstream openspec change stops treating bold labels as metadata] → the
  `-m openspec` test fails first; the fallback is to move the line after the last
  scenario, which needs no reader change on ds2's side.
- [Hand-written lines in other shapes] → the tolerant reader (D4) takes any
  backticked citation; a line it cannot key is reported as drift rather than ignored.
- [Two copies of a citation can disagree] → D5 reports it on every `handoff check`;
  the acceptance entry stays the one parity trusts.
- [A citation-only fix hides a spec that really is stale] → requirement text names no
  paths (the schema's rule), the spec's line is checked by D5, the new ranges are
  still resolved, and the key's recorded verdicts go stale through the scenario hash,
  so the harness re-runs the scenario against the corrected evidence (D9).

## Migration Plan

Nothing migrates. New runs get the lines. An existing, not-handed-off run gets them per
change with `ds2 propose <run> --only <slug> --redraft` (free under D7's conditions).
Rollback is reverting the code: specs that carry lines stay valid, and the reader's
exclusion is the only thing that keeps added lines `untouched` in a target.

## Open Questions

None. Both were settled on 2026-11-09:

- A citation-only fix to an acceptance entry no longer warns `W_HANDOFF_SPEC_STALE`; the
  key stays `evidence-only` (D9).
- The design's Rule Details line does not gain the anchor: the spec line already shows
  it next to the requirement, and asking the design prompt for it would move the design
  call key, so a backfill redraft would no longer be free.
