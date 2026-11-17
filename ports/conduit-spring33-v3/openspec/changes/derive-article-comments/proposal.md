# Proposal

## Why

The legacy system lets users discuss articles through comments, but the behavior is only implicit in code. Several behaviors look like defects: listing is not limited to the article, deletion ignores the article in the URL, and the following flag looks reversed. The rebuilt system needs an explicit, traceable contract for the commenting capability, so each behavior can be confirmed or corrected deliberately rather than carried over by accident.

## What Changes

- Define how a comment is created on an article. The author is always the current user, and only the comment body is accepted from the client. A client-supplied author is ignored (RULE-036).
- Define the outcome of creating a comment. Success returns the comment with a created status (201) and a location. Failure returns validation errors with an unprocessable status (422) (RULE-007).
- Define that every comment action requires an existing article. An unknown article identifier yields a not-found outcome, whose exact mapping is still to be confirmed (RULE-008).
- Define comment listing. Legacy behavior returns all comments under a `comments` key, without filtering by article, and without per-comment author or following details (RULE-035).
- Define comment deletion. Only the author can delete their own comment, and the delete is permanent. The article in the URL does not constrain which comment is removed, and no response body is returned (RULE-028).
- Define comment presentation. The comment's internal id and author id are hidden. The author is included, along with a following flag. In legacy behavior the flag checks whether the author follows the viewer (RULE-045).
- Suspected defects (RULE-028, RULE-035, RULE-045) and open questions (RULE-007, RULE-008, RULE-036) are recorded in design.md. They are not stated as requirements.

**Out of scope:** authentication and session plumbing, how not-found errors are handled globally, routing and infrastructure, persistence details, and UI presentation. Article, user and follow management are also out of scope, except where comments reference them.

## Capabilities

### New Capabilities
- `content/comments`: Creating, listing, deleting and presenting comments on articles, including authorship stamping and the not-found outcome for a missing article (RULE-007, RULE-008, RULE-028, RULE-035, RULE-036, RULE-045).

### Modified Capabilities

None.

## Impact

- Adds a new spec at `specs/content/comments/spec.md`. It has one requirement for each of the six rules above.
- Affects the comment endpoints for create, list and delete, and the way a comment is presented to clients.
- Clients depend on the listing, deletion and following-flag behavior. Fixing the suspected defects would change those contracts, so the decisions are deferred to design.md.
- No new dependencies.
