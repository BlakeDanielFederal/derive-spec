# Proposal

## Why

The legacy system's sign-in and token-based access control are undocumented, and the rebuilt system needs a verified contract for them. Credential checking, token issuance, token lifetime and enforcement on protected endpoints form one security-critical capability. Several behaviors are ambiguous in the legacy code and need explicit requirements and open questions before the rebuild.

## What Changes

- Define credential login: a client submits an email and password. On success it receives a signed access token for the user, together with the user's data. On failure it receives a 401 Unauthorized response. An unknown email and a wrong password give the same response (RULE-005, RULE-053).
- Define token issuance: tokens are signed with an application-level secret (RULE-047). They expire 48 hours after issue unless the caller sets a different expiry (RULE-048).
- Define token verification: a presented token is accepted only if its signature is valid and it has not expired. The claims are then made available to the caller (RULE-006).
- Define protected-endpoint enforcement: every endpoint not explicitly exempt requires a bearer token in the Authorization header. A request whose token is invalid or expired, or whose user no longer exists, is rejected with 401 Unauthorized. Otherwise the identified user becomes the current user (RULE-042).
- Define the public exemptions: login, user registration, profile viewing and tag listing need no authentication (RULE-049).
- No **BREAKING** changes. This is a new specification derived from legacy behavior.

Open questions are recorded in design.md, not in the requirements:
- The error body key differs between login (`error`) and protected endpoints (`errors`).
- Whether the user data returned at login excludes sensitive fields.
- How a missing Authorization header is handled, and whether it could cause a server error instead of 401.
- Whether a missing signing secret is silently accepted.
- How expiry is enforced at verification.

**Out of scope:** user registration and profile behavior beyond their exemption from authentication, tag content, password storage and hashing, user serialization, routing and framework plumbing, secret provisioning and infrastructure, and any UI.

## Capabilities

### New Capabilities
- `identity-access/authentication`: Credential login, signed access-token issuance with a 48-hour lifetime, token verification, bearer-token enforcement on protected endpoints, and the list of public endpoints exempt from authentication (RULE-005, RULE-006, RULE-042, RULE-047, RULE-048, RULE-049, RULE-053).

### Modified Capabilities
<!-- None: no existing specs cover this behavior. -->

## Impact

- **APIs:** the login endpoint (`POST /api/auth/login`) and the Authorization-header contract for all protected endpoints. Response statuses and bodies are part of the client-facing contract.
- **Security:** token signing secret handling, token lifetime and error-response consistency. Several items are flagged as suspected defects for SME review.
- **Dependencies:** every protected endpoint in the system depends on this capability. User registration, profiles and tags depend on it only for their exemption.
- **Traceability:** each requirement in the delta spec cites its RULE id and the legacy file:line range.
