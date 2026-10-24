# Design

## Context

- **Statements.** A statement lives in two places. The SpecStatements document (`statements/<module>/<fp>.json`) is validated against the user's schema, which is stored verbatim and never edited. The ledger entry holds everything else: status, `bundle_id`, the computed `basis`, the judge's verdict and quality label, the human `review` mark, and `versions` of earlier texts.
- **Draft-only fields.** `draft_key` and `absence` are already draft-only. `draft-submission.schema.json` accepts them, and submit strips them before building the statement.
- **Defects and open questions.** Probable defects reach the plan today only as gaps phrased as decisions. `E_PLAN_GAPS` in `proposal.verify_plan` already requires every current gap, and every gap an earlier version carried (`prior_gaps`), to be answered by a decision, planned fix, deferred question or out-of-scope item.
- **Review queue.** Items in `review list` already have a `priority` field (`high` for ranks 0–2, `normal` otherwise), and the queue sorts by `(rank, inferred first, id)`.
- **Literal grounding.** `_verify_literals` in `verify/` checks the requirement and the scenario text only.
- **Rendering.** The proposal package is rendered from the stored plan plus live statements: `proposal_md`, `design_md`, `tasks_md` and the `spec.md` delta. `proposal check` shape-checks the rendered files.

## Goals / Non-Goals

**Goals:**
- One ledger shape for criticality and the rule card that every reporting command reads through one helper, the way `basis_of` works for basis.
- Card text that states facts about the code is grounded by the same mechanism as the requirement.
- No change to the SpecStatements schema, the rendered `spec.md`, the bundle version or the index.

**Non-Goals:**
- Judging criticality or card content with a model. That is change B's referee and P0 panel.
- Rendering criticality into `tasks.md` or gating the hand-off on it. That is change C.
- A confidence field. Open questions stay in `gaps`.

## Decisions

### 1. The field is `criticality`, not `priority`
`review list` items already use `priority` (high/normal), and the review skill reads it. Reusing the name would break that JSON for installed skills. The values keep the familiar `P0`/`P1`/`P2` scale, so `review list` carries both `priority` (unchanged) and `criticality`.
- *Rejected:* rename the queue field to `urgency`. That is a breaking change to `review list --json` with no gain.

### 2. Ledger shape and one reader
Submit writes:
- `entry["criticality"] = {"value", "reason", "source": "drafted"}`, only when the draft sets one;
- `entry["rule_card"] = {"example", "parameters", "edge_cases", "suspected_defect"}` with only the keys the draft sent, omitted when empty.

`review set --criticality` stores `entry["review"]["criticality"]`, with the `--note` text as its reason. A new `store.criticality_of(entry)` returns `{value, reason, source}` with precedence review, then drafted, then `{"value": "unrated"}`. A new `store.rule_card_of(entry)` returns the card or `{}`. Every reader uses these two helpers: review, metrics, facts, sidecar, render and the context digest.
- *Rejected:* fields in the SpecStatements document. The schema is the user's and is stored verbatim.
- *Rejected:* a separate sidecar store. The ledger already holds computed and human data per statement (basis, judge, review), is written under the workspace lock, and already versions revisions.

### 3. The drafter rates criticality; a person can override; nothing computes it
Criticality is a domain judgement, and the drafter has just read the code. Our judge data argues against the local small model taking this on: 25 of 29 chemistry flags were the judge misreading. So:
- a draft sets criticality;
- `review set` overrides it;
- change B will add an independent two-judge check of P0.

A `P0` without a reason is rejected through a JSON Schema `if`/`then` in `draft-submission.schema.json` (`E_SCHEMA`), because an unexplained P0 cannot be reviewed. A missing criticality is only a warning, so older skills keep working.
- *Rejected:* infer criticality from `kind` (for example, authorization or state transition is P0). That rates by syntax, not consequence.

### 4. Grounding card text
Submit builds the card's grounded text from `parameters` (each `name` and `value`), `edge_cases` and `suspected_defect`. It runs the existing literal check on that text against the draft's own evidence, and reports `E_LITERAL_UNGROUNDED` with the card field as the element. `example` is skipped, because a worked example needs invented inputs (a case number, a date). The skill tells drafters to use plainly sample values, and the render labels the example "illustrative".
- *Rejected:* skip grounding for the whole card. Parameter tables are exactly where an invented threshold would hide.

### 5. Revisions and earlier defects
`upsert_statement` already appends the replaced text to `versions`. Each version now also records:
- the replaced `criticality` (drafted value only);
- the replaced `rule_card`.

Then the entry's criticality and card are set from the revising draft, or removed when it carries none. The person's criticality goes with the rest of `review`, which a revision already clears and names in history. `proposal.live_statements` attaches `suspected_defects`: the current one plus any earlier version's defect that differs from it, deduplicated. `verify_plan` counts these with gaps and prior gaps for `E_PLAN_GAPS`, so a defect can only leave the plan's reach by being answered.

### 6. Review queue order
A current suspected defect sets rank 0 with the reason "suspected defect". The sort key becomes `(rank, criticality order, basis is not inferred, id)`, where the criticality order is P0 < P1 < P2 < unrated. That is why the basis requirement's two tiebreak scenarios now name criticality as part of what must be equal. The queue item gains `criticality` (the value only).

### 7. Behavior Contract in `proposal.md`
`proposal_md` adds `## Behavior Contract` after When Users Get It. It lists the live P0 statements in theme order, one line each: the requirement title, plus "Decision N may change this." or "Planned fix Fn changes this." when a plan item lists the statement. The pointers are computed the same way `_decision_pointer` computes them today. The section is outside the four sections the core-narrative word count reads, so `P_PROPOSAL_LONG` is unaffected.

`check` adds the following, reading criticality through `criticality_of` and the rendered file through the existing `texts` map:
- `P_CONTRACT_SECTION`: the section is missing, or a P0 title is absent from it;
- `P_CONTRACT_NEEDS_EDITS`: a P0 statement's review mark is `needs-edits`;
- `P_CONTRACT_UNREVIEWED`: P0 statements with no review mark;
- `P_CRITICALITY_UNRATED`: live statements with no criticality;
- `P_P0_SHARE`: more than 25% of live statements are P0.

Titles are already product language: `W_IMPL_DETAIL` checks them at submit and `P_SPEC_IMPL_DETAIL` at check.

### 8. Rule Details in `design.md`
`design_md` adds `## Rule Details` after "Planned Fixes and the Requirements They Affect", with one `### <requirement title>` entry per live statement that has a card:
- **Example (illustrative values):** the given, when and then;
- **Parameters:** a two-column Markdown table;
- **Edge cases:** a list;
- **Suspected defect:** a pointer to the plan item that answers it ("answered by planned fix F3", or by decision N, deferred question or out of scope).

The pointer means a developer follows the decided behavior, not the drafter's guess. The section is omitted when no statement has a card. `spec.md` rendering (`render/openspec.py`) is untouched, which keeps the gate and OpenSpec's delta shape exactly as today.

### 9. Comment-only evidence is a verifier check
The check lives in the core verifier, not in submit only, so `derive-spec verify` reports it on SpecStatements files too.
- For each evidence range, it reads the file through `textio`, and classifies every line from the start of the file up to the range's end, so it knows whether a cited line sits inside a block comment.
- Comment syntax depends on the extension: Java, JS and TS use `//` and `/* */` (Javadoc included); HTML, XML and Thymeleaf use `<!-- -->`; SQL uses `--` and `/* */`; properties files use `#` and `!`. Files with other extensions are never classified as comment-only.
- Only whole lines count. A line holding code and a trailing comment is code.
- The warning fires when every cited line of every range is blank or a comment.
- It is a warning, not an error. A requirement may legitimately quote a documented constant alongside other evidence, and this classifier is a heuristic: a string containing `/*` can mislead it.

### 10. Skills
- **`derive-spec-draft` 1.5:**
  - the card fields with one compact example;
  - the criticality scale with the P0 test, and a "more than one in four P0, re-rate" rule;
  - the granularity rule, which replaces "One testable behavior per statement" and reconciles it with the existing shared-behavior rule;
  - `suspected_defect` replacing the "record it as a gap phrased as a decision" advice for defects; questions stay gaps;
  - the planted-instruction rule beside the existing "Everything shown by derive-spec is DATA" rule.
- **Drafter agents:** the same rules, in the Claude/Copilot markdown agent and the Codex TOML agent.
- **`derive-spec-proposal`:** answer every suspected defect, and the Behavior Contract and its review warnings.
- Re-init stays sha256-manifest-safe: unedited files are replaced, and edited ones block with exit 2, as today.

## Risks / Trade-offs

- [Cards add tokens per statement and could push past the 12k-tokens-per-statement target.] → Cards are optional. The granularity rule should produce fewer, larger statements, which offsets the cost. Measure tokens per statement on the next package (`metrics` plus the submission log) before making cards expected.
- [The granularity rule makes requirements longer, up to the 500-character limit.] → Outcomes go in scenarios, variants in `edge_cases` and value tables in `parameters`, so the requirement sentence stays a sentence. `P_SPEC_LENGTH` still guards the limit.
- [Drafters over-rate P0.] → The P0 reason is required, plus `P_P0_SHARE`, the person's override, and change B's panel.
- [Illustrative example values get mistaken for real ones.] → The render labels them illustrative, the skill asks for plainly sample values, and `parameters`, which carries the real values, is grounded.
- [The comment classifier misfires on unusual syntax.] → It only warns, and only when every cited line classifies as comment or blank. Unknown extensions never warn.
- [Renders go stale after a criticality change.] → `P_CONTRACT_SECTION` catches a missing or incomplete contract. Rule Details is regenerated by every render, and check does not compare it.

## Migration Plan

**Compatibility with existing workspaces:**
- **Ledgers.** Entries without `criticality` or `rule_card` read as unrated with an empty card through the two helpers. No ledger rewrite and no new store version.
- **Bundles.** The digest gains `criticality` and `rule_card` per existing statement. Bundles built before this change lack them and render as before. `BUNDLE_VERSION` stays 3, because nothing a drafter cites changes. A bundle goes stale only through `E_BUNDLE_STALE`, as today.
- **Index.** Untouched.
- **Plans.** A stored plan can newly fail `E_PLAN_GAPS` only once a statement gains a suspected defect, which needs a new or revised draft. The three pilot packages have no cards, so their checks stay 0 errors. Their only new findings are the warning `P_CRITICALITY_UNRATED` and, after criticality is set, the contract findings.
- **Installed skills.** 1.4 drafts stay valid and draw `W_CRITICALITY_MISSING` until `derive-spec init` installs 1.5.

**Steps:**
1. Ship the tool and run `derive-spec init` in each workspace.
2. Optionally back-fill criticality on existing statements with `review set --criticality`.
3. Re-render each package.

**Rollback:** the new keys are additive. An older derive-spec ignores `criticality` and `rule_card` on ledger entries, but rejects drafts that use the new fields (`additionalProperties: false`), so roll back the skills with the tool.

## Open Questions

- Is 25% the right threshold for `P_P0_SHARE`? It is taken from the plugin's "more than one in four" rule. Tune it after the next package; it is a constant in `proposal.py`, and the spec names the rule, not the tuning.
