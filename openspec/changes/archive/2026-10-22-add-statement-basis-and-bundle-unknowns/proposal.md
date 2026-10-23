# Proposal

## Why

The verifier proves a citation is grounded in a bundle, but it cannot say how much the bundle itself leaves out. Context building silently drops call edges below 0.5 confidence, so any dispatch with three or more candidates vanishes without a trace. It also cuts off at depth 6 and stubs methods past the character budget. A drafter shown that bundle writes requirements that look complete. This is worst for absence claims ("SHALL NOT notify"), and the pilot-2 judge already flagged one such statement. Reviewers and the proposal stage then cannot tell which requirements rest on inferred dispatch or on a partial view of the code.

The idea comes from REA's evidence model: separate what was observed from what was inferred, and treat missing coverage as unknown, never as absence.

## What Changes

- Context bundles gain a computed `unknowns` section listing what the bundle does not show: dropped low-confidence call edges (ambiguous dispatch candidates) and methods shown only as stubs, trimmed, or cut off by the depth limit. `context show --text` prints it.
- Each method in a bundle records its path confidence, the best over all paths from the entry point of the lowest edge confidence on the path, and the sub-certain edges on that best path, so a statement can be traced back to the edges it depends on.
- Submit computes a `basis` for every accepted statement from its evidence and the bundle: `direct`, or `inferred` with the reasons (ambiguous dispatch edge, expansion past a stub). The agent does not self-label. The basis is stored on the ledger entry, not in the SpecStatements document.
- Draft statements may declare `absence: true`. When the bundle has open unknowns, submit warns with `W_ABSENCE_UNPROVEN`. A `SHALL NOT` / `MUST NOT` requirement without the flag gets `W_ABSENCE_UNDECLARED`.
- The basis is carried into the traceability sidecar, the review queue ranking, the proposal facts and `metrics`.
- Bundles issued before this change are treated as unmeasured, not as having no unknowns.
- The `derive-spec-draft` skill and the drafter subagent are updated to read the unknowns and to record gaps for them.

Out of scope:
- Runtime observation, obligation ledgers and the gap registry from the REA comparison (separate changes).
- Changes to Joern export, the linker or call-edge construction. Unknowns are reported from the existing index.
- Showing basis inside rendered `spec.md` text. It lives in the sidecar and review tooling for now.
- Any change to the SpecStatements schema.

Pipeline stages touched: context, submit, review, proposal, render (sidecar only), and the draft skill.

Schema, finding codes and flags: `DraftSubmission` statement gains optional `absence`; new findings `W_ABSENCE_UNPROVEN` and `W_ABSENCE_UNDECLARED`; bundle version 2 becomes 3. No new CLI flags. Installed skills in target repos need `derive-spec init --force` to pick up the new draft skill, but old skills keep working because `absence` is optional.

## Capabilities

### New Capabilities
- `bundle-unknowns`: what a context bundle declares it does not show, how that is rendered for the drafter, and how pre-existing bundles are treated.
- `statement-basis`: the computed direct or inferred basis of an accepted statement and where it is surfaced (ledger, sidecar, review queue, proposal facts, metrics).
- `absence-claims`: how negative requirements are declared and checked against a bundle's open unknowns.

### Modified Capabilities

## Impact

- Code: `context.py` (build, render_text, bundle version), `submit.py` and `verify/__init__.py` (basis and absence findings), `store.py` (ledger `basis`, cleared on revise), `review.py`, `proposal.py`, `metrics.py`, `render/traceability.py`.
- Schemas: `draft-submission.schema.json` only.
- Skills: `derive-spec-draft` and the drafter subagent for Claude, Copilot and Codex.
- Docs: `docs/architecture.md` (finding codes, bundle v3).
- Existing workspaces: ledgers without `basis` and v2 bundles stay readable.
