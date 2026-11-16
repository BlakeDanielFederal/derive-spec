# Proposal

## Why

The API must restrict access to authenticated users, and the legacy system's rules for login, token issuance, token verification and bearer-token enforcement are not yet captured as a behavior contract. Without a spec, the rebuilt system risks diverging from legacy behavior on who can obtain a token, how long it stays valid, and which endpoints are open.

## What Changes

- Define credential login: a user supplies an email and password and receives an authentication token. If the email is unknown or the password is wrong, the system returns the same 401 Unauthorized response for both, so callers cannot tell which one failed (RULE-006).
- Define token issuance: tokens carry an expiry time, 48 hours from issue by default. A caller may supply a different expiry (RULE-053).
- Define token verification: a presented token is accepted only if its signature is valid and it has not expired. Its claims are then available to the caller (RULE-007).
- Define bearer-token enforcement: every request to a protected endpoint must carry a valid token that identifies an existing user. A missing token, an invalid token, or a token for a user who no longer exists gets a 401 Unauthorized response. The token is taken from the end of the Authorization header, and any scheme prefix is accepted (RULE-046).
- Define the public exemptions: login, tag listing, profile viewing and user registration work without a token. All other endpoints, including article listing and viewing and comment listing, require one (RULE-054).
- Open points are recorded in design.md, not in the requirements. They are whether the accepted signing algorithm should be pinned, which jwt gem version is in use, and the exact HTTP response for token-library errors (RULE-007).

**Out of scope:** user registration and profile behavior beyond their exemption from authentication, password storage and hashing, secret-key management and deployment configuration, UI and client-side token storage, and the framework and library plumbing behind these behaviors.

## Capabilities

### New Capabilities
- `identity-access/authentication`: Login with email and password, token issuance with a 48-hour default expiry, token signature and expiry verification, bearer-token enforcement on protected endpoints, and the list of public endpoints exempt from authentication (RULE-006, RULE-007, RULE-046, RULE-053, RULE-054).

### Modified Capabilities

None.

## Impact

- **API behavior:** the login endpoint and the 401 responses for failed login and for unauthorized access to protected endpoints. The 401 body differs between the two cases: `error` on login and `errors` on protected access. Consumers of the rebuilt API need to know this.
- **Access control:** all non-exempt endpoints depend on this capability. Other capabilities, such as articles, comments, profiles and tags, rely on the public-versus-protected split defined here.
- **Security posture:** the unpinned token algorithm and the accept-any-scheme header parsing are flagged for review in design.md.
- **Dependencies:** a token-signing library and a configured secret key. Their details belong in design.md.
