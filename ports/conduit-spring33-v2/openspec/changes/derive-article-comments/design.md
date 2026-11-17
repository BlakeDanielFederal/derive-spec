# Design

## Context

The legacy commenting behavior lives in two places: the comment model (`app/models/comment.rb`) and the comments controller (`app/controllers/comments_controller.rb`). See proposal.md - Why for motivation. The rules are small, but several look defective. The design therefore has to separate behavior that is confirmed from behavior that is only observed.

Constraints that shape the approach:

- Every requirement traces to a cited legacy line range. Requirements record what the legacy code does, not what it probably meant to do.
- Suspected defects and below-High-confidence questions are kept out of SHALL text. They are listed under Open Questions.
- Authentication, article lookup and follow mechanics belong to other capabilities. This capability only relies on them: a current user, an article found by slug, and a follow relationship.

## Goals / Non-Goals

**Goals:**

- Give commenting one explicit behavior contract that covers create, validate, list, delete and represent.
- Keep the contract testable, so each suspected defect can later be confirmed or corrected by a deliberate decision.
- Record the legacy behavior as observed, including the questionable parts.

**Non-Goals:**

- Correcting suspected defects before an SME answers. The design does not silently fix listing scope, deletion matching or the `following` direction.
- Designing persistence, routing, serialization framework or authentication.
- Defining a new error model. Status codes stay as the legacy code produces them.

## Decisions

### D1: Comments are created through the current user, with only `body` accepted (RULE-024)

Authorship comes from the current user and never from client input. Only `body` is permitted, so a client cannot post as someone else or choose the article by any route other than the URL slug. The response is 201 on success and 422 with the errors on a validation failure. An unknown slug gives 404.

*Alternative considered:* accept a user or article identifier in the payload. Rejected because it would let a client forge authorship, and the legacy code does not allow it.

### D2: Validation is split between body-on-create and required ownership (RULE-015, RULE-031)

The body is required only when a comment is created, so a later update may blank it. The contract keeps this asymmetry because the rule cites it explicitly. Ownership by a user and an article is a separate rule, and its enforcement depends on a framework default that has not been confirmed (see Open Questions).

*Alternative considered:* require the body on every save. Rejected for now because it would change observed behavior. It can be revisited as a deliberate change.

### D3: Deletion is scoped through the current user's own comments (RULE-023)

Deletion looks the comment up among the current user's comments, so another user's comment is simply not found. This scoping gives ownership protection without a separate permission check. The article in the URL is not part of the lookup. The not-found outcome for another user's comment is treated as observed, not as an intended denial response.

*Alternative considered:* load the comment globally and then check ownership, returning 403. Rejected as the baseline because it differs from the legacy outcome. It stays a candidate if the SME wants an explicit denial.

### D4: Listing is recorded as returning all comments (RULE-046)

The legacy listing returns every comment and ignores the article. The contract records this as observed. Because this is almost certainly a defect, the requirement is isolated so that correcting it to article scope is a small, local change.

*Alternative considered:* specify article-scoped listing now. Rejected because requirements must trace to legacy behavior. The correction should be an explicit decision after SME confirmation.

### D5: Representation omits internal identifiers and adds a `following` flag (RULE-003)

The serialized comment leaves out `id` and `user_id` and adds a `following` flag. The legacy flag tests whether the comment author follows the viewer. The contract records that direction as observed and flags it as a suspected reversal.

*Alternative considered:* specify viewer-follows-author now. Rejected for the same traceability reason as D4.

## Risks / Trade-offs

- [Carrying forward a defect] Listing scope, deletion matching and the `following` direction may be reproduced as faults. → Each is isolated in its own requirement and listed in Open Questions for an SME decision.
- [Information leak across articles] Listing returns all comments to any caller. → Resolve the listing-scope question before exposing the endpoint beyond the legacy behavior.
- [Unconfirmed framework default] If required ownership is not enforced, comments without a user or article could be saved. → Confirm the configuration and add a test for it.
- [Unexpected status on another user's comment] A 404 may be reported where clients expect 401 or 403. → Settle the expected response with the SME before finalizing the API contract.
- [Update can blank a body] Because the body is validated only on create, an update may leave an empty comment. → Kept as observed, and noted as a possible follow-up.

## Rule Details

- RULE-003 → Comment JSON with author following flag → app/models/comment.rb:7-12
- RULE-015 → Comment body required on create → app/models/comment.rb:2-2
- RULE-023 → Comment deletion limited to own comments → app/controllers/comments_controller.rb:18-20
- RULE-024 → Comment creation attributed to current user → app/controllers/comments_controller.rb:8-16
- RULE-031 → Comment belongs to user and article → app/models/comment.rb:4-5
- RULE-046 → Comment listing returns all comments → app/controllers/comments_controller.rb:4-6

## Open Questions

- **RULE-003 (Medium confidence, suspected defect):** The `following` check is reversed. It tests whether the comment author follows the viewer, not whether the viewer follows the author. SME question: should `following` mean the viewer follows the comment author?
- **RULE-023 (Medium confidence, suspected defect):** The comment is not checked against the article in the URL, so any of the user's comments can be deleted through any article slug. Another user's comment probably raises RecordNotFound, which gives 404 rather than 401 or 403. SME questions: must the comment belong to the article in the URL? What response is expected for another user's comment?
- **RULE-031 (Medium confidence):** Required ownership relies on the Rails `belongs_to` default. SME question: is `belongs_to_required_by_default` enabled in this app's configuration?
- **RULE-046 (High confidence, suspected defect):** Listing is not scoped to the article, so comments leak across articles. Should the rebuild scope listing to the requested article?
- **RULE-015 (High confidence, edge case):** An update may blank the body. Is this intended, or should the body be required on every save?

## Recorded decisions (implementation)

The tasks build the legacy behavior; the Open Questions stay open. Observed and kept: the index returns every comment in the system, oldest first, with `following` false (rendered without a viewer); create reads only the top-level `body` (a `{"comment": {...}}` envelope is ignored, so it answers 422), answers 201 with the bare comment and a Location of `/comments/<id>`; delete looks the comment up among the current user's comments only, whatever the slug (another user's comment, or a non-numeric id, answers 404 and keeps the row; success answers 204); an unknown article answers 404 on all three routes; every route needs a token (401 first).

- **RULE-031 enforcement in the target:** the `comments.user_id` and `comments.article_id` columns are NOT NULL with foreign keys (Flyway V1, mirroring db/schema.rb), and the `Comment` entity maps both with `optional = false`. Over HTTP the author is always the current user and the article the slug's, so a missing one never reaches storage. `CommentRequiresTest` fails if either constraint is removed.
