# Proposal

## Why

The legacy system lets users discuss articles through comments, but the behavior is only implicit in the code. Several rules look defective: listing is not scoped to an article, deletion ignores the article in the URL, and the follow indicator looks reversed. The rebuilt system needs an explicit, testable contract for commenting, so each behavior can be confirmed or corrected before it is carried forward.

## What Changes

- Introduce a commenting capability for articles that covers creating, validating, listing, deleting and representing comments.
- **Creation (RULE-024):** An authenticated user posts a comment with a body on an existing article. The comment is attributed to that user and the system answers with a created status. If validation fails, the system answers 422 with the errors. An unknown article gives a not-found result.
- **Validation (RULE-015, RULE-031):** A body is required when a comment is created. Every comment must belong to both a user and an article. The legacy code does not require a body on later updates. Whether the ownership requirement is enforced depends on a framework default that has not been confirmed.
- **Ownership of deletion (RULE-023):** A user can delete only their own comments, because lookup is limited to the user's own comments. Another user's comment is treated as not found, not as forbidden. The legacy code does not check that the comment belongs to the article in the URL.
- **Listing (RULE-046):** Listing returns all comments in the system, not only those of the requested article. This is a suspected defect, and the legacy behavior is recorded as observed.
- **Representation (RULE-003):** A comment is presented with a `following` flag for the author. The legacy code tests whether the author follows the viewer, which is the reverse of the likely intent. The internal `id` and `user_id` are left out of the output.
- Suspected defects and open questions (RULE-003, RULE-023, RULE-031, RULE-046) are documented in design.md. They are not stated as SHALL requirements.

### Out of scope

- Authentication and session handling, and how the current user is identified.
- Article creation and lookup, and the follow and unfollow mechanics themselves.
- Routing, persistence, serialization framework and other infrastructure.
- UI presentation of comments.

## Capabilities

### New Capabilities
- `engagement/comments`: Creating, validating, listing, deleting (own comments only) and representing comments on articles (RULE-003, RULE-015, RULE-023, RULE-024, RULE-031, RULE-046).

### Modified Capabilities

None.

## Impact

- **Specs:** adds `specs/engagement/comments/spec.md`.
- **Legacy sources traced:** the comment model and the comments controller.
- **API surface:** comment list, create and delete endpoints nested under an article. These return the 201, 422 and 404 statuses described above.
- **Dependencies:** relies on the user, article and follow-relationship capabilities. These are not changed here.
- **Risk:** the rebuild must decide, using the SME questions in design.md, whether to keep or correct the legacy behavior for listing scope, article-to-comment matching on deletion, the direction of the `following` flag, and the denial response for another user's comment.
