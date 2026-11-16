# Proposal

## Why

The rebuilt system needs a clear, verified behavior contract for article commenting: creating, listing, deleting and representing comments. The legacy behavior is only implicit in code, and it contains apparent defects (unscoped listing, a possibly reversed follow flag). Capturing it as a spec now lets the rebuild keep the intended behavior and resolve the open questions on purpose.

## What Changes

- Define comment creation: a signed-in user adds a comment to an article identified by its slug. Only the body is accepted from the client, and the comment is always attributed to the current user. Success returns a 201 with the created comment (RULE-027).
- Define comment deletion: a user can delete only comments that belong to them. A comment id that is not among the user's own comments is treated as not found rather than explicitly rejected. The comment is not checked against the article in the request (RULE-024).
- Define comment listing: the legacy list returns all comments across all articles, not only those of the requested article (RULE-052). This is recorded as observed behavior. The suspected defect and the intended per-article scoping are raised in design.md as an open question.
- Define comment representation: a serialized comment omits its own id and the author's user id. It includes the author as a nested user and a `following` flag. With no viewer, `following` is false (RULE-003). The legacy flag checks whether the comment author follows the viewer, which looks reversed. This is flagged in design.md for SME confirmation.
- Open questions for design.md, not SHALL text: per-article scoping of the list, whether a deleted comment must belong to the article in the URL, and the direction of `following`.

### Out of scope

- Authentication and session handling, and routing or transport plumbing.
- Persistence and database infrastructure.
- Article, user and follow-management behavior, except where comments reference them.
- UI presentation.
- Comment editing, moderation and notifications, which the legacy rules do not cover.

## Capabilities

### New Capabilities
- `engagement/comments`: creation of comments attributed to the current user (RULE-027), deletion limited to the owner's own comments (RULE-024), listing (RULE-052), and the comment representation with author and following flag (RULE-003).

### Modified Capabilities

None.

## Impact

- New spec: `specs/engagement/comments/spec.md`, covering RULE-003, RULE-024, RULE-027 and RULE-052.
- Legacy code the rules trace to: the comment model (`app/models/comment.rb:7-12`) and the comments controller (`app/controllers/comments_controller.rb:4-20`).
- Consumers of the comments API in the rebuilt system will depend on this contract, in particular the listing scope and the meaning of `following`.
- No new dependencies.
