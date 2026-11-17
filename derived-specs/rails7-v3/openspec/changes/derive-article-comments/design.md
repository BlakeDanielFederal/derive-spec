# Design

## Context

The legacy commenting capability lives in two files: `app/controllers/comments_controller.rb` (create, index, destroy, and a `set_article!` filter) and `app/models/comment.rb` (the JSON presentation). See proposal.md - Why for motivation.

Constraints that shape the approach:

- Every comment action first loads an article by slug (RULE-008). Several actions then fail to use it. Listing ignores it (RULE-035) and deletion does not scope by it (RULE-028).
- Authorship comes from the current user, never from the client (RULE-036). Whether authentication is enforced upstream is not visible in these files.
- Serialization is done by a model-level `as_json` override that takes the current user as a second argument (RULE-045). The list render does not pass that argument (RULE-035).
- Spec requirements state observed legacy behavior only. Suspected defects and unconfirmed behavior are recorded under Open Questions and are not stated as SHALL text.

## Goals / Non-Goals

**Goals:**

- Give each of the six rules one traceable requirement in `content/comments`, as the proposal says.
- Keep the legacy contract observable and unchanged, so a later correction is a deliberate decision.
- Separate confirmed behavior from suspected defects and unverified assumptions.

**Non-Goals:**

- Fixing the suspected defects in this change. Each needs a product decision first.
- Deciding global not-found handling or authentication enforcement. Both belong to the application base layer and are outside this capability.
- Redesigning serialization, routing or persistence.

## Decisions

**D1. Specify legacy behavior as-is, including suspected defects.**
The specs describe what the code does (unscoped listing, unscoped delete, the following check as written). The proposal states that clients depend on these behaviors. Silently correcting them would change contracts without confirmation. *Alternative:* specify the "intended" behavior (article-scoped listing and delete, viewer-follows-author). This was rejected because intent is unconfirmed (RULE-028, RULE-035 and RULE-045 are Medium or carry open SME questions). The defects are flagged below so a later change can adopt the corrected behavior.

**D2. Authorship is derived server-side and the client may supply only `body`.**
RULE-036 and RULE-007 both show that only the body is permitted. A client-supplied author is therefore ignored rather than rejected. The rebuilt system should keep that: it prevents impersonation and keeps the create contract small.

**D3. Create outcome is two-way: 201 with the comment and a location, or 422 with errors.**
This follows RULE-007 directly. The location depends on a comment route that has not been confirmed (see Open Questions). The requirement states the outcome without naming a concrete URL.

**D4. A missing article is a distinct not-found outcome for all comment actions.**
RULE-008 makes the article lookup a precondition. The spec states that the outcome is "not found" and does not fix the HTTP mapping, because that depends on global error handling, which is out of scope.

**D5. Delete is a hard delete limited to the requester's own comments.**
RULE-028 is P0 because it is the only ownership control in this capability. The ownership check is part of the contract. The lack of article scoping is recorded as a defect, not as a requirement. Alternative: soft delete. Rejected because the legacy code has no status or flag.

**D6. Presentation hides `id` and `user_id` and adds `author` and `following`.**
This follows RULE-045. The list render omits the current-user argument, so listed comments lack the author and following details (RULE-035). The spec records both paths as observed.

## Risks / Trade-offs

- [Unscoped listing exposes comments from other articles (RULE-035)] → Keep as the documented legacy contract. Raise in Open Questions so the owner can choose to scope it.
- [Delete through any article URL can remove the user's comment on another article (RULE-028)] → Impact is limited to the author's own comments. Confirm and, if desired, scope in a follow-up change.
- [The following flag may be reversed (RULE-045)] → Specify as written. A fix would invert client-visible values, so it needs explicit sign-off.
- [Create may raise an error instead of a clean 401 if no current user exists (RULE-036), or if no comment route exists for the location (RULE-007)] → Treat as unverified. Resolve with the SMEs before implementation.
- [Not-found mapping is unconfirmed (RULE-008)] → The spec stays at the "not-found outcome" level.
- Trade-off: preserving defects keeps compatibility but delays correctness. Fixing them now would be safer for users but would change client contracts without confirmation.

## Rule Details

- RULE-007 → Comment creation outcome (201 with location, 422 with errors) → app/controllers/comments_controller.rb:11-15
- RULE-008 → Article must exist for comment actions → app/controllers/comments_controller.rb:24-26
- RULE-028 → Only the author can delete a comment → app/controllers/comments_controller.rb:19-19
- RULE-035 → Comment listing returns all comments under `comments` → app/controllers/comments_controller.rb:4-6
- RULE-036 → Comment authorship stamped from the current user → app/controllers/comments_controller.rb:9-9
- RULE-045 → Comment JSON hides ids and adds author and following flag → app/models/comment.rb:7-12

## Open Questions

- RULE-035 (suspected defect, High confidence): `Comment.all` ignores the loaded article, so comments from other articles are exposed. Should listing be limited to the article in the URL? Also, should listed comments include author and following details, since the current user is not passed to `as_json`?
- RULE-028 (suspected defect, Medium): The article loaded by `set_article!` does not scope the delete, so a user's comment on any article can be deleted through any article's URL. Should delete be limited to comments on the article in the URL? What response status should delete return, given that no body is rendered?
- RULE-045 (suspected defect, Medium): `following` checks whether the author follows the viewer (`user.following.include? current_user`). Is it meant to show whether the viewer follows the author? If so, the direction is reversed. With a nil current user the flag is effectively false.
- RULE-007 (Medium): The location is given as the comment record, which needs a comment route. Does that route exist? If not, would a successful create raise an error?
- RULE-008 (Medium): How does ApplicationController handle RecordNotFound? Is it a 404?
- RULE-036 (Medium): Is authentication enforced for create in ApplicationController? If `@current_user` is nil, does this line raise an error instead of returning 401?
