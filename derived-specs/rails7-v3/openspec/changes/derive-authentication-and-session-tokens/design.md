# Design

## Context

The legacy Rails API authenticates callers with a signed JSON web token. Four places define the contract: the token concern (`app/controllers/concerns/json_web_token.rb`), the base controller's request guard (`app/controllers/application_controller.rb`), the login controller (`app/controllers/authentication_controller.rb`), and the route table (`config/routes.rb`). See proposal.md (Why) for motivation.

Constraints that shape the approach:

- Tokens are stateless. Nothing is stored server-side, so a token stays valid until it expires or the user record is deleted.
- The signing secret is the framework's application secret. Its storage is out of scope.
- The request guard runs for every endpoint that is not explicitly exempted. Which endpoints are exempted is not established by the rules in this group (see Open Questions).
- The JWT library, not application code, decides what counts as an undecodable, badly signed or expired token.

## Goals / Non-Goals

**Goals:**

- Keep one credential format: a signed token with a 48-hour lifetime, issued only by login.
- Keep failure responses uniform so callers and attackers cannot distinguish an unknown account from a wrong password.
- Make every token failure on a protected endpoint end in the same 401.
- Keep the route surface minimal, so only the listed actions exist.

**Non-Goals:**

- Token refresh, revocation or logout. The legacy behavior has none.
- Password hashing internals, registration details and secret management.
- Per-resource authorization, such as who may delete a comment or article.
- Normalizing email case or the Authorization header format. Both are legacy quirks to preserve, not improve, in this change.

## Decisions

**Stateless signed tokens with a fixed 48-hour expiry (RULE-001).** The expiry is stored as epoch seconds in the payload and enforced by the library at decode. The rule forces this. Keeping expiry inside the token means no session store is needed. Alternatives considered: server-side sessions, which would allow revocation but add state the legacy system does not have. Refresh tokens would shorten exposure but add a new flow outside this contract.

**Uniform 401 for all token failures (RULE-004).** Missing, undecodable, badly signed, expired and deleted-user cases all produce the same `{errors: 'Unauthorized'}` response. Callers need only one failure path, and the response does not reveal why a token failed. The user is looked up on every request, which is why a deleted user is rejected even while the token is still unexpired. Alternative: trust the token's user id without a lookup. That would be cheaper, but deleted accounts would keep access until expiry.

**Token read as the last word of the Authorization header (RULE-004).** Any scheme prefix is accepted. The rebuild preserves this so existing clients keep working. Strict `Bearer` parsing is an alternative, but it could break clients that send another prefix. Whether to tighten it is an open question rather than a silent change.

**Login returns the same 401 for unknown email and wrong password (RULE-005).** This hides whether an account exists. Email lookup is exact and case-sensitive, so a differently cased email fails. The login response uses `{error: ...}`, while the request guard uses `{errors: ...}`. The two keys differ, and the specs should describe each as it is.

**Minimal route surface under `/api` (RULE-041).** Users get only show and create, comments get only index, create and destroy, and tags get only index. Omitting routes is the cheapest way to make user update, user delete and comment edit impossible. Alternative: declare the routes and reject them in controllers, which adds code paths that must also be tested.

## Risks / Trade-offs

- [No revocation: a leaked token is valid for up to 48 hours] → Accepted legacy behavior. Mitigate operationally by rotating the application secret, which invalidates all tokens.
- [Rotating the secret logs out every user] → Treat rotation as a deliberate, announced action.
- [Ignored scheme prefix permits malformed headers] → Low security impact because the signature is still verified. Preserved for client compatibility.
- [Missing-header behavior depends on the JWT library raising a decode error for a nil token] → Cover with a test that sends no header. A library upgrade that changes this could surface as a server error instead of a 401.
- [Case-sensitive email lookup can reject users who type a different case] → Preserved as legacy behavior. Changing it would alter which logins succeed.
- [The per-request user lookup adds one database read to every protected call] → Accepted in exchange for immediate effect when a user is deleted.

## Rule Details

- RULE-001 → Token lifetime → app/controllers/concerns/json_web_token.rb:8-11
- RULE-004 → Bearer token required on protected endpoints → app/controllers/application_controller.rb:4-18
- RULE-005 → Login with email and password → app/controllers/authentication_controller.rb:4-13
- RULE-041 → API routes and auth surface → config/routes.rb:5-26

## Open Questions

- RULE-004 (Medium confidence): Is a missing Authorization header meant to always return 401? The code passes nil to the JWT decode call and relies on the library to raise a decode error. This is an assumption, not an explicit check.
- RULE-004 (suspected defect): The scheme prefix is ignored, so any word before the token is accepted. Should the rebuild require `Bearer`?
- RULE-004 (suspected defect, harmless in practice): A token whose payload has no user id leads to a lookup with nil, which raises not-found and returns 401. The outcome is correct but depends on that incidental behavior.
- RULE-041 (Medium confidence): Which of these endpoints require authentication, and who may delete a comment or article? The route table alone does not say. Authorization of deletion is excluded from this change until the SME answers.
- RULE-001 (High confidence, no SME question): The signing algorithm is the library default and the secret is not shown in the cited lines. This is recorded here for completeness, and no answer is needed to proceed.
