# Proposal

## Why

The legacy system has no behavior contract for the user account lifecycle: registration, uniqueness of identities, reading and updating the current account, the public representation of a user, and account deletion. The rebuilt system needs a verified, traceable specification of these behaviors before they are re-implemented.

## What Changes

- Introduce a specification for user registration. Anyone can register with a username, email, password and optional image and bio. A valid registration is saved and returned with a created status. A failed validation returns an unprocessable status with the error list (RULE-027).
- Require email and username to be unique when an account is created. A duplicate fails validation (RULE-016). Uniqueness is not re-checked on update, and the check is case-sensitive. These are recorded as suspected defects in design.md, not as requirements.
- Specify that an authenticated user can read their own account and update it (username, email, password, image, bio). Only the caller's own account can be edited. A failed update returns an unprocessable status with the errors (RULE-026).
- Specify the public user representation. Only email, username, bio and image are exposed (RULE-050).
- Specify the exposed account operations. Registration and profile lookup are available by user id. The current user can be read, and updated with PUT only. No other user operations are offered (RULE-054, RULE-055).
- Specify account deletion. Destroying a user also destroys their articles and comments (RULE-020). Deletion is otherwise constrained by foreign keys, and join rows for tags, favorites and followers are not cleaned up. There are no soft-delete or status fields (RULE-039). Open questions and suspected defects about orphaned comments and join rows go to design.md.

**Out of scope:** password strength rules and model-level validation details beyond uniqueness, token and authentication mechanics, database and infrastructure plumbing, and UI. Article, comment and follow behavior is covered by other changes, except where account deletion affects them.

## Capabilities

### New Capabilities
- `identity-access/user-accounts`: User account lifecycle. It covers registration (RULE-027), uniqueness of email and username on create (RULE-016), current-user read and self-update (RULE-026), the public user representation (RULE-050), the routed account operations (RULE-054, RULE-055), and account deletion with its cascade (RULE-020, RULE-039).

### Modified Capabilities

(none)

## Impact

- Adds one new spec, `specs/identity-access/user-accounts/spec.md`, with requirements derived from RULE-016, 020, 026, 027, 039, 050, 054 and 055.
- Legacy sources traced: the user model, the users controller, the route definitions and the database schema.
- Affects the API surface under `/api/users` and `/api/user`.
- No new dependencies. No existing specs are modified.
