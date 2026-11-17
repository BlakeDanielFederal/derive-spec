# Proposal

## Why

The rebuilt system needs a clearly specified contract for how callers prove their identity: how they log in, what credential they receive, how long it lasts, and how protected endpoints reject callers who lack a valid credential. The legacy behavior is currently implicit in code, so it is captured as requirements before the rebuild relies on it.

## What Changes

- Define login with email and password. A matching user receives their email, username, bio and image plus a session token. Any failure, including an unknown email or a wrong password, returns the same unauthorized response, so account existence is not revealed. Email matching is exact and case-sensitive (RULE-005).
- Define session token issuance. Each token expires 48 hours after login and is signed with the application secret. Expired tokens are rejected (RULE-001).
- Define bearer-token enforcement on protected endpoints. A request is unauthorized if the token is missing, malformed, badly signed, expired, or names a user that no longer exists. Otherwise the token's user becomes the current user. The authorization scheme prefix is ignored, and only the last word of the header is read as the token (RULE-004).
- Define the API route surface that callers reach. Users can only be shown and created, comments can only be listed, created and deleted, and tags can only be listed. Users cannot be updated or deleted through the API, and comments cannot be edited (RULE-041).
- Open questions and suspected defects stay out of the requirement text and go in design.md. These are the handling of a missing Authorization header, the ignored scheme prefix, and which endpoints require authentication (RULE-004, RULE-041).

No existing behavior is intentionally changed, and nothing here is **BREAKING**.

### Out of scope

- Storage and management of the application secret.
- Password hashing internals and user registration details.
- Authorization of who may delete comments or articles, pending SME confirmation.
- Article, comment and tag behavior beyond the route surface.
- Infrastructure, framework wiring and UI.

## Capabilities

### New Capabilities
- `identity/authentication`: Email and password login, 48-hour signed session tokens, bearer-token enforcement on protected endpoints, and the API route surface that defines the authentication entry points (RULE-001, RULE-004, RULE-005, RULE-041).

### Modified Capabilities

None.

## Impact

- Adds the delta spec `specs/identity/authentication/spec.md`.
- Affects the login endpoint, token issuance, request authorization for all non-exempt endpoints, and the API route table.
- Every client that calls the API depends on this contract, because it determines the credential format and the unauthorized responses.
- No new external dependencies are introduced.
- Legacy sources: the JSON web token concern, the application controller, the authentication controller, and the routes file.
