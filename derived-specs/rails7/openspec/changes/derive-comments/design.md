# Design

## Context

The legacy comment behavior lives in two places: the comment model's serialization (`app/models/comment.rb:7-12`) and the comments controller (`app/controllers/comments_controller.rb:4-20`). The behavior is implicit in code, and two of the four rules show apparent defects (unscoped listing, a possibly reversed `following` flag). See proposal.md - Why for motivation and scope.

Constraints that shape the approach:

- The spec is a behavior contract derived from the legacy code. Every requirement traces to a cited range. Suspected defects stay out of SHALL text and are recorded here.
- Comments depend on authentication, articles (looked up by slug), users and follow relationships. Those are out of scope and are consumed as given.

## Goals / Non-Goals

**Goals:**

- Preserve the observed legacy behavior of comment create, list, delete and representation in a form the rebuild can implement and test.
- Make the points where legacy behavior looks unintended visible, so they are resolved on purpose before the rebuild depends on them.

**Non-Goals:**

- Fixing the suspected defects in this change. Corrections wait for SME answers (see Open Questions).
- Designing storage, routing, authentication or follow management.
- Adding editing, moderation, notifications or pagination.

## Decisions

**D1. Attribute comments to the current user and accept only the body (RULE-027).**
The client can supply only `body`. The author is always the authenticated user. This prevents a client from posting as someone else, and the legacy code forces it by permitting only `:body` and setting the user id server-side. Alternative: accept a user id from the client. Rejected, because it allows impersonation and the legacy code does not do it.

**D2. Scope deletion through the current user's own comments (RULE-024).**
The comment is looked up among the current user's comments. A foreign or unknown id yields not-found, not an explicit forbidden response. This avoids revealing whether another user's comment exists. Alternative: look up globally, then return 403 on mismatch. Rejected for now, because it differs from legacy and leaks existence. The spec records the observed behavior, and the article-membership check is left open (see Open Questions).

**D3. Record listing as observed, unscoped (RULE-052).**
The spec captures what the legacy code does: all comments from all articles are returned. The intended per-article scoping is not written as a requirement, because it is unconfirmed. Alternative: specify per-article scoping now. Rejected, because it would silently change the contract before an SME confirms it.

**D4. Representation omits internal identifiers and nests the author (RULE-003).**
The comment's own id and the author's user id are omitted. The author is a nested user, and `following` is a boolean that is false when there is no viewer. The direction of `following` is kept as legacy computes it, pending confirmation. Alternative: reverse the direction now. Rejected, because the intended meaning is a guess.

## Risks / Trade-offs

- [Consumers rely on unscoped listing] → Flag it as observed behavior and resolve scoping before consumers integrate.
- [Reversed `following` misleads clients, which would show the wrong follow state] → Keep the behavior isolated to the representation so a fix is one change, and get SME confirmation.
- [Deleting via a comment id under any article URL] → Documented as observed. Adding an article-membership check later would be a behavior change that needs a spec update.
- [Omitting the comment id means clients cannot address a comment for deletion from the payload] → Observed in legacy. Confirm this is intended when the client contract is reviewed.

## Rule Details

- RULE-003 → Comment representation with author following flag → app/models/comment.rb:7-12
- RULE-024 → Users delete only their own comments → app/controllers/comments_controller.rb:18-20
- RULE-027 → Comment creation attributed to current user → app/controllers/comments_controller.rb:8-16
- RULE-052 → Comment list returns all comments → app/controllers/comments_controller.rb:4-6

## Open Questions

- RULE-003 (Medium confidence, suspected defect): `following` is computed as whether the comment author's following list includes the viewer, which is the author following the viewer. The likely intent is that the viewer follows the author. SME question: should `following` mean the viewer follows the comment author?
- RULE-024 (Medium confidence): the comment is not checked against the article in the URL. SME question: should the comment be required to belong to the article in the URL?
- RULE-052 (suspected defect; High confidence in the observation): the list ignores the article and returns all comments from all articles. It is probably meant to be scoped to the article's comments. SME question: confirm per-article scoping is the intended behavior.
