# Design

## Context

This design covers the `identity-access/authentication` capability. See proposal.md (Why, What Changes) for motivation. The legacy Rails API enforces access control in three places:

- `AuthenticationController.login` checks credentials and returns a token.
- `JsonWebToken` is a concern that encodes and decodes signed tokens.
- `ApplicationController.authorize_request` runs before every action in controllers that do not skip it.

Constraints that shape the approach:

- Token signing uses a JWT library and a single configured secret key. Key management is out of scope.
- The 401 body differs by path: `{error: 'Unauthorized'}` on login and `{errors: 'Unauthorized'}` on protected access (RULE-006, RULE-046). The rebuilt system must keep this difference, because clients may depend on it.
- Public access is declared per controller by skipping authorization. It is not a central allow-list (RULE-054).

## Goals / Non-Goals

**Goals:**
- Reproduce the legacy observable behavior for login, token issuance, token verification, bearer enforcement and public exemptions, as the specs state it.
- Keep authentication as one enforcement point that every protected endpoint passes through by default (secure by default, opt-out for public endpoints).
- Make the suspected defects and unconfirmed behaviors visible so they can be decided before implementation.

**Non-Goals:**
- Changing the legacy behavior silently. Hardening changes (pinning the algorithm, strict `Bearer` parsing) are not part of this change unless the open questions are resolved that way.
- User registration, profile behavior, password hashing and storage, secret-key rotation, and client-side token storage.
- Refresh tokens, revocation lists and logout. The legacy rules define none of them.

## Decisions

### D1. Stateless signed tokens with an embedded expiry
A token is a signed payload with an `exp` claim. The default lifetime is 48 hours, and a caller may supply another expiry (RULE-053). Verification needs only the signature and the clock (RULE-007). Alternative: server-side sessions. They would allow revocation, but they would change the contract, because the legacy rules define no session state.

### D2. Deny by default, with per-endpoint opt-out
Authorization runs for every controller unless a controller explicitly exempts itself. The exemptions are login, tags index, profiles show and users create (RULE-054, RULE-046). Alternative: a central allow-list of routes. It is easier to audit, but it differs from the legacy structure. Where an endpoint is protected or public by default, the legacy outcome must be kept, including articles index/show and comments index requiring a token.

### D3. Identical failure response for unknown email and wrong password
Both failures return the same 401 so callers cannot tell which one failed (RULE-006). This is required by the rule. It prevents account enumeration through the response body. Response timing is not addressed by the rule.

### D4. Token taken from the last segment of the Authorization header
The token is the last space-separated segment, and any scheme prefix is accepted (RULE-046). The rebuilt system keeps this, because clients may send a different prefix. Alternative: require `Bearer`. This is stricter but could break existing clients, so it is raised as an open question.

### D5. Every verification failure maps to one 401
A missing token, a bad signature, an expired token, and a token whose user no longer exists all return `{errors: 'Unauthorized'}` (RULE-046). The user lookup on every request is what makes deletion take effect before token expiry. The cost is one lookup per request.

### D6. Algorithm left as the library default
Encoding uses the library default (HS256) and decoding passes no algorithm (RULE-053, RULE-007). This design keeps that behavior but does not call it safe. See Open Questions.

## Risks / Trade-offs

- [Unpinned algorithm on decode. Acceptance depends on the jwt gem version] → Confirm the gem version and decide whether to pin HS256 explicitly. Pinning should not change valid-token behavior.
- [Any scheme prefix is accepted, and a header with a single segment is treated as a token] → Keep for compatibility. Review whether to restrict it.
- [Stateless tokens cannot be revoked before the 48-hour expiry, except by deleting the user] → Accepted. Revocation is a new capability and out of scope.
- [A caller-supplied expiry could allow very long-lived tokens] → Limit the callers that may supply it. The legacy rules do not show which callers do.
- [Two different 401 body shapes (`error` and `errors`)] → Document them in the specs and keep both.
- [Login responses may differ in timing between unknown email and wrong password] → Not covered by the legacy rules. Consider constant-time handling if enumeration matters.
- [Per-controller opt-out can be forgotten on new controllers] → Default is protected, so a mistake fails closed.

## Rule Details

- RULE-006 → Login with email and password → app/controllers/authentication_controller.rb:4-13
- RULE-007 → Token signature and expiry verification → app/controllers/concerns/json_web_token.rb:13-16
- RULE-046 → Bearer token required for API access → app/controllers/application_controller.rb:4-18
- RULE-053 → Token expiry window → app/controllers/concerns/json_web_token.rb:8-11
- RULE-054 → Public endpoints exempt from authentication → app/controllers/tags_controller.rb:2-2

## Open Questions

- **Suspected defect (RULE-007, Medium confidence): no algorithm is passed to decode.** Acceptance of algorithms depends on the jwt gem version and is not pinned in the file. SME question: which jwt gem version is in use, and should the algorithm be pinned?
- **RULE-007 (Medium): which caller handles the JWT exceptions, and what HTTP response does it return?** The proposal and RULE-046 describe `JWT::DecodeError` as giving 401 `{errors: 'Unauthorized'}`. Confirm that all token-library errors, including expiry and signature errors, take that path.
- **RULE-053 (Medium): confirm the expiry and algorithm behavior.** The panel demoted this rule from P0. The cited lines match: `exp` is integer epoch seconds with fractions truncated, the default is 48 hours, and the library default algorithm applies (HS256 per the jwt gem). SME question: confirm that HS256 is intended, and that the payload mutation (the caller's hash gains `exp`) has no consumer that relies on it.
- **RULE-054 (Medium): confirm the exemption list.** The rule was re-cited after a wrong citation, and the cited line (`tags_controller.rb:2-2`) covers only the tags exemption. SME question: confirm the skips for login, profiles show and users create in their own controllers, and confirm that articles index/show and comments index require a token.
- **Suspected defect (RULE-046, High confidence): any scheme prefix is accepted.** The last space-separated segment is used as the token. Decide whether the rebuilt system should require `Bearer`.
