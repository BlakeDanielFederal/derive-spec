# Design

## Context

The legacy Rails API has one authentication path. `AuthenticationController#login` checks credentials and issues a token. `JsonWebToken` (a controller concern) encodes and decodes tokens. `ApplicationController#authorize_request` enforces the bearer token on every endpoint that is not explicitly exempt. See proposal.md - Why for motivation.

Constraints that shape the approach:

- Token lifetime, signing and decoding all live in `JsonWebToken`. `JsonWebToken` has no error handling of its own, so how a bad token becomes an HTTP response depends entirely on its callers.
- The signing key comes from the application's `secret_key_base`. It is read once at module load and converted with `to_s`.
- Login and protected endpoints use different error-body keys (`error` vs `errors`).
- Password storage, hashing and user serialization are outside this capability. The login response depends on them, though.

## Goals / Non-Goals

**Goals:**
- Record the observed legacy behavior as a contract the rebuild can be checked against. This covers login, token issuance, token verification, the 48-hour lifetime, bearer enforcement and the public exemptions.
- Keep the externally visible behavior (statuses, body keys, header name, route) separate from internal structure, so the rebuild can choose its own structure.
- Keep suspected defects out of the requirement text and list them as open questions.

**Non-Goals:**
- Fixing the suspected defects. The design records the legacy behavior, and any fix needs an SME decision first.
- Designing refresh tokens, revocation, logout or role-based authorization. The legacy code has none of these.
- Choosing a replacement for the deprecated secrets API or a secret-provisioning scheme.

## Decisions

### D1. Keep issuance and verification in one token component, separate from enforcement
The rules put signing and expiry (RULE-047, RULE-048) and decoding (RULE-006) in a single module. Request enforcement (RULE-042) is a separate step that calls it. The rebuild should keep this split so that the token contract can be verified without HTTP. The alternative was to merge token handling into the request filter. We rejected it because login also needs issuance, and the filter would then have to be reused outside request handling.

### D2. Stateless signed tokens with a symmetric secret
The token carries only `user_id` and `exp`, and it is signed with the application secret using the library's default algorithm (RULE-047). The code names no algorithm, so the contract says "library default" and does not name HS256 as a requirement. The alternatives were server-side sessions or asymmetric signing. The legacy system uses neither, and adopting either would change the client contract, so they are out of scope.

### D3. Default 48-hour expiry, overridable by the caller
A fixed default lifetime is applied at issuance, and a caller-supplied expiry overrides it (RULE-048). Login uses the default. We preserve the override because it is observable behavior of the encode function, even though no cited caller uses it.

### D4. Indistinguishable login failures
An unknown email and a wrong password return the same 401 (RULE-005). This is a deliberate-looking property: it avoids revealing which emails are registered. The rebuild must preserve it.

### D5. Enforcement is deny-by-default with explicit exemptions
Every endpoint requires a token unless it is exempted (RULE-042). The exemptions are login, registration, profile show and tag listing (RULE-049). Deny-by-default means a new endpoint is protected unless someone opts it out. The alternative, opt-in protection, would be riskier. The exemption list is part of the contract and any change to it is a security-relevant change.

### D6. Preserve the two error-body shapes as observed
Login returns `{error:'Unauthorized'}`. Protected endpoints return `{errors:'Unauthorized'}`. The spec records both as-is. Unifying them would be a client-visible change, so it is held as an open question and not decided here.

## Risks / Trade-offs

- [A missing signing secret silently becomes an empty string, so tokens are signed with an empty key] → The rebuild should fail at startup if the secret is absent. Whether that is acceptable is an open question.
- [A missing or nil Authorization header may raise an error that `authorize_request` does not rescue, giving a 500 instead of 401] → Verify the behavior of `JsonWebToken.decode` on nil input and cover it with a test before the rebuild relies on it.
- [Login may return sensitive user fields, depending on `User#as_json`] → Confirm the serialized fields in the user-serialization capability and test the login response.
- [A 48-hour token cannot be revoked, because there is no server-side state] → Accepted legacy trade-off. Revocation is a non-goal.
- [Differing error keys (`error` vs `errors`) are a client contract hazard] → Keep both as-is until an SME decides.
- [`Rails.application.secrets` is deprecated in newer Rails versions] → A rebuild on a newer framework must source the same secret by another means. This is a migration detail, not a behavior change.

## Rule Details

- RULE-005 → Login with email and password → app/controllers/authentication_controller.rb:4-13
- RULE-006 → Token verification on decode → app/controllers/concerns/json_web_token.rb:13-16
- RULE-042 → Bearer token required for protected endpoints → app/controllers/application_controller.rb:4-18
- RULE-047 → Token signing with the application secret → app/controllers/concerns/json_web_token.rb:6-10
- RULE-048 → Token lifetime of 48 hours → app/controllers/concerns/json_web_token.rb:8-9
- RULE-049 → Public endpoints exempt from authentication → app/controllers/tags_controller.rb:2-6
- RULE-053 → Login endpoint → config/routes.rb:6-6

## Open Questions

- RULE-005 (Medium): How long is the token valid, and does `User#as_json` exclude the password digest? The login response may leak sensitive fields. Suspected defect: the error key is `error` here but `errors` elsewhere.
- RULE-006 (Medium): Which callers invoke `decode`, and how do they turn its exceptions into HTTP responses? A review panel said the rule overstates expiry enforcement. `JWT.decode(token, SECRET_KEY)` is called with default verification, and the exact expiry behavior should be confirmed before the spec treats it as guaranteed.
- RULE-042 (Medium): What does `JsonWebToken.decode` do with a nil header, and how does it handle token expiry? Suspected defect: only `RecordNotFound` and `JWT::DecodeError` are rescued, so another error type on a missing header (for example `NoMethodError`) would give a 500 instead of 401. This is unverified.
- RULE-047 (Medium): Is a missing `secret_key_base` acceptable? Suspected defect: a nil secret becomes an empty string through `to_s`, so tokens would be signed with an empty key and nothing would raise an error. The secret is also read once at module load, and `Rails.application.secrets` is deprecated. The review panel demoted this rule's priority from P0, so please confirm the priority with an SME.
- RULE-053 (High, priority to confirm): The review panel demoted this rule from P0 because it is only a route mapping. Confirm the priority with an SME. Changing the path is an API-contract matter.
- Should the error-body key be unified across login and protected endpoints? This is a client-contract decision.
