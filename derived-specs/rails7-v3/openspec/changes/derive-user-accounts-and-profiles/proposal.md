# Proposal

## Why

The rebuilt system needs an explicit, verifiable contract for the user account lifecycle: how people sign up, view and update their own account, how account data is exposed publicly, and what happens to their content when an account is removed. These behaviors are currently only implicit in the legacy code, so they must be captured as specs before they can be rebuilt faithfully.

## What Changes

- Define unauthenticated sign-up: a visitor submits username, email, password and optionally image and bio. On success the system creates the account and responds with the created user (public fields only) and a location for it. On validation failure it responds with an errors payload. A missing user payload is rejected as a bad request. No token is issued at sign-up, so the client must log in separately (RULE-038).
- Define the current-user view: an authenticated caller with a valid token receives their own email, username, bio and image (RULE-043).
- Define self-service profile update: an authenticated user updates only their own account, with no user identifier supplied. Success returns the updated user. Validation failure returns an error response (RULE-016).
- Define public user serialization: wherever a user is output as JSON, only email, username, bio and image are exposed (RULE-039).
- Define cascade deletion of user content: when a user is destroyed, their articles and comments are destroyed, and follower relationships are removed with them (RULE-020).
- Open questions are recorded in design.md, not as requirements:
  - Whether a password must be sent on every update (RULE-016).
  - The shape of the error body on update, which lacks the errors wrapper that sign-up uses (RULE-016).
  - How users are retired, since no delete endpoint was found (RULE-020).
  - Confirmation of the priority of open registration and of the missing sign-up token (RULE-038).
- No **BREAKING** changes. This is a new spec set for the rebuilt system.

**Out of scope:** login and token issuance, token verification mechanics, password hashing and storage, article and comment behavior beyond the cascade, follower and profile-follow features, routing and framework plumbing, infrastructure, and any UI.

## Capabilities

### New Capabilities
- `identity/user-accounts`: user account lifecycle covering sign-up (RULE-038), current-user view (RULE-043), own-profile update (RULE-016), public user serialization (RULE-039), and cascade deletion of a user's content (RULE-020).

### Modified Capabilities

None.

## Impact

- **Legacy sources traced:** the users controller (`app/controllers/users_controller.rb:2-24`) and the user model (`app/models/user.rb:22-39`).
- **APIs:** the sign-up, current-user and profile-update endpoints, and the JSON shape of any response that includes a user.
- **Data:** user records, plus their articles, comments and follower join rows through the deletion cascade.
- **Dependencies:** relies on the authentication capability for token validation. That capability is specified separately.
- **Specs:** adds `specs/identity/user-accounts/spec.md` with one requirement per rule listed above.
