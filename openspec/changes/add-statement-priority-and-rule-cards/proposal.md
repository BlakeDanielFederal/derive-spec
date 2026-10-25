# Proposal

## Why

The business rules the code-modernization plugin extracted from the same legacy app read as more complete than derive-spec's statements. derive-spec's grounding is stricter, so the gap is not accuracy. The cause is that derive-spec has nowhere to put what makes a rule usable:

- concrete example values;
- the parameter tables (for example, status by meeting type);
- edge cases;
- an explicit "this looks like a defect".

All statements also weigh the same. Across 219 pilot statements the cited ranges have a median of 6 lines, there is no notion of which requirements must not break, and a defect like CASE-013's (an email failure reported as a successful deletion) can pass unflagged. This change adds those fields while leaving the user's SpecStatements schema untouched. It comes before the referee and test-closure changes, because both of them key on priority.

## What Changes

- **Priority on every new statement.**
  - Drafts may set `priority` to `P0`, `P1` or `P2`. A `P0` also needs a one-line `priority_reason`.
  - Submit stores it on the ledger entry, never in the statement document.
  - A draft without it is accepted with the new warning `W_PRIORITY_MISSING`.
  - `review set --priority P0|P1|P2` lets a person set or override it.
  - `review list` puts P0 statements first within each rank.
  - **BREAKING** (`review list` output only): each item's `priority` now holds `P0`/`P1`/`P2`/`unrated`. The old `high`/`normal` value moves to a new `urgency` field. No installed skill reads it.
  - `derive-spec metrics` counts statements by priority.
- **Rule cards.** Drafts may add these draft-only fields:
  - `example`: one worked example as given / when / then, with concrete, illustrative values;
  - `parameters`: name and value pairs, such as thresholds, rates and code-to-meaning tables;
  - `edge_cases`;
  - `suspected_defect`: one sentence saying what looks wrong and what is probably intended.

  Submit stores the card on the ledger, and a revision replaces it, keeping the old card in the entry's versions. Quoted strings and numbers in `parameters`, `edge_cases` and `suspected_defect` must appear in the cited lines, under the existing `E_LITERAL_UNGROUNDED`. `example` values are illustrative and exempt. The card appears in four places:
  - the bundle's `existing_statements` digest;
  - `proposal facts`;
  - the traceability sidecar;
  - a new `## Rule Details` section of the rendered `design.md`.

  `spec.md` is unchanged.
- **Suspected defects must be answered by the plan.** A statement's current or earlier `suspected_defect` counts as an open question for the existing `E_PLAN_GAPS` check. A statement with one is listed at rank 0 in `review list`.
- **Behavior Contract.** The rendered `proposal.md` gains a `## Behavior Contract` section listing the P0 requirements in product language, with a pointer to any decision or planned fix that changes them. `derive-spec proposal check` gains:
  - `P_CONTRACT_SECTION` (error): P0 statements exist but the section is missing;
  - `P_CONTRACT_NEEDS_EDITS` (error): a P0 statement's review mark is `needs-edits`;
  - `P_CONTRACT_UNREVIEWED` (warning): a P0 statement has no review mark;
  - `P_PRIORITY_UNRATED` (warning): live statements have no priority;
  - `P_P0_SHARE` (warning): more of the package's live statements are P0 than the new `derive-spec.yaml` setting `p0_share_max` allows (default 0.25, one in four).
- **Comment-only evidence.** The new submit warning `W_EVIDENCE_COMMENT_ONLY` flags a statement whose every cited line is a comment, a blank line or documentation text, rather than executable code or markup.
- **Draft skill 1.5, plus the Claude, Copilot and Codex drafter agents.** They teach the new fields and three rules:
  - **Granularity:** one statement per business decision, carrying its outcomes and side effects as scenarios. Split only when another feature owns the effect, or the effect is decided independently. Branch variants go in `edge_cases`, and value tables in `parameters`.
  - **Defects:** probable defects go in `suspected_defect` instead of being folded into a gap.
  - **Planted instructions:** instruction-shaped text found in code is reported to the user and never followed.

**Pipeline stages touched:** `submit`, `review`, `proposal` (facts, check, render) and `render` (the sidecar), plus `context` (the existing-statements digest). Not touched: `graph`, `assign`, `judge`, `handoff`.

**Out of scope:**
- the citation referee and the two-judge P0 panel, and duplicate folding (change B);
- closing statements against tests that ran, and the tasks generator's MockMvc fix (change C);
- `derive-spec status` and Workflow scripts (change D);
- widening bundles across layers and slice-set bundles;
- automatic detection of instruction-shaped text in bundles;
- back-filling priority or cards for existing statements, which a person can do with `review set` or a `revise:` draft.

## Capabilities

### New Capabilities

- `statement-priority`: how a statement's priority (P0/P1/P2) is drafted, stored, overridden by a person, ordered in the review queue and counted in metrics.
- `rule-cards`: the draft-only rule-card fields (worked example, parameters, edge cases, suspected defect): their grounding, storage and revision; where they appear; the plan's duty to answer suspected defects; the draft skill's granularity rule.
- `behavior-contract`: the proposal package's list of P0 requirements, and the checks that keep it on reviewed ground.
- `untrusted-source`: treating legacy source as data. This covers the comment-only evidence warning and the draft skill's handling of instruction-shaped text.

### Modified Capabilities

- `statement-basis`: the review-queue order scenarios now break ties by priority before basis.

## Impact

- **Schemas:**
  - `draft-submission.schema.json` gains optional draft fields: `priority`, `priority_reason` (required when `priority` is `P0`), `example`, `parameters`, `edge_cases` and `suspected_defect`.
  - `spec-statements.schema.json` is unchanged.
  - Drafts from older installed skills stay valid, because every new field is optional. They draw `W_PRIORITY_MISSING` until the skill is re-installed.
- **Finding codes:**
  - new: `W_PRIORITY_MISSING`, `W_EVIDENCE_COMMENT_ONLY`, `P_CONTRACT_SECTION`, `P_CONTRACT_NEEDS_EDITS`, `P_CONTRACT_UNREVIEWED`, `P_PRIORITY_UNRATED`, `P_P0_SHARE`;
  - changed: `E_LITERAL_UNGROUNDED` also covers card fields, and `E_PLAN_GAPS` also counts suspected defects.
- **CLI:**
  - `review set` gains `--priority`;
  - **BREAKING:** `review list` items' `priority` changes from high/normal to `P0`/`P1`/`P2`/`unrated`, and the old value moves to `urgency`;
  - `derive-spec.yaml` gains `p0_share_max` (default 0.25);
  - `metrics` gains `by_priority`;
  - `proposal facts` statements gain `priority` and `rule_card`.
- **Code:** `submit.py`, `store.py`, `review.py`, `metrics.py`, `proposal.py`, `context.py` (the digest), `render/traceability.py`, `verify/` (literal grounding of card fields, comment-only evidence) and `cli.py`.
- **Skills and agents:** `derive-spec-draft` goes from 1.4 to 1.5. The drafter agents for Claude, Copilot and Codex change. The `derive-spec-proposal` skill learns the Behavior Contract and suspected defects. Installed copies in target repos update with `derive-spec init`; locally edited copies block re-init as today.
- **Existing workspaces:** ledger entries without priority or a card read as unrated with an empty card, and no command fails. On the pilot, `proposal check` will warn `P_PRIORITY_UNRATED` until priority is set.
- **Docs:** README (the findings list and the draft fields) and `docs/architecture.md` (submit stage, proposal rendering, phase status).
