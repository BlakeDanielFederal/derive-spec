# Tasks

Open Questions in design.md were reviewed. None changes what gets built here. The missing-header, scheme-prefix and nil-user-id behaviors are preserved as legacy and covered by tests. Authorization of comment and article deletion is excluded from this change.

## 1. Session token lifetime and signing (RULE-001)

- [ ] 1.1 Write tests for the RULE-001 rows in tests/test-plan.md (token issued with expiry 48 hours after issuance as epoch seconds, signed with the application secret; expired token rejected as invalid), run them, and verify they fail (red) because the behavior is not yet implemented.
- [ ] 1.2 Implement token issuance with a 48-hour expiry in the payload and signing with the application secret, with decode rejecting expired and badly signed tokens, and verify the issuance and expired-token tests now pass.
- [ ] 1.3 Re-run the RULE-001 tests, record each test-plan row `green` with the exact command that passed, run `python .derive-spec/parity/harness.py openspec/changes/derive-authentication-and-session-tokens`, and verify the harness reports no RULE-001 mismatch.

## 2. Bearer token required on protected endpoints (RULE-004)

- [ ] 2.1 Write tests for the RULE-004 rows in tests/test-plan.md (valid token proceeds with that user as current user; missing header, malformed token, bad signature, expired token, and deleted user each give 401 `{errors:'Unauthorized'}`; token is the last space-separated word, so any scheme prefix is accepted; a token payload without a user id gives 401), run them, and verify they fail (red).
- [ ] 2.2 Implement the request guard on non-exempt endpoints: read the last word of the Authorization header, decode it, load the user on every request, set the current user, and return 401 `{errors:'Unauthorized'}` on any decode or not-found failure. Verify the valid-token and deleted-user tests pass.
- [ ] 2.3 Add a test that sends no Authorization header and verify it returns 401 rather than a server error. This guards the assumption that a nil token raises a decode error, and the test must fail if a library upgrade changes that.
- [ ] 2.4 Re-run the RULE-004 tests, record each test-plan row `green` with the exact command that passed, run `python .derive-spec/parity/harness.py openspec/changes/derive-authentication-and-session-tokens`, and verify the harness reports no RULE-004 mismatch.

## 3. Login with email and password (RULE-005)

- [ ] 3.1 Write tests for the RULE-005 rows in tests/test-plan.md (successful login returns 200 with email, username, bio, image and a token; wrong password, unknown email, and email differing only in case each return 401 `{error:'Unauthorized'}` with identical bodies), run them, and verify they fail (red).
- [ ] 3.2 Implement login with exact, case-sensitive email lookup and password authentication, issuing the token from RULE-001 and returning the same 401 for unknown email and wrong password. Verify all login tests pass.
- [ ] 3.3 Add an integration test that logs in, then calls a protected endpoint with the returned token, and verify it succeeds with that user as current user.
- [ ] 3.4 Re-run the RULE-005 tests, record each test-plan row `green` with the exact command that passed, run `python .derive-spec/parity/harness.py openspec/changes/derive-authentication-and-session-tokens`, and verify the harness reports no RULE-005 mismatch.

## 4. API route surface (RULE-041)

- [ ] 4.1 Write routing tests for the RULE-041 rows in tests/test-plan.md (matching paths under /api dispatch to the listed actions; users only show and create; comments only index, create and destroy; tags only index; user update, user delete and comment edit are not routable), run them, and verify they fail (red).
- [ ] 4.2 Implement the route table under /api with only the listed actions and verify the routing tests pass, including that unlisted user and comment routes match no route.
- [ ] 4.3 Re-run the RULE-041 tests, record each test-plan row `green` with the exact command that passed, run `python .derive-spec/parity/harness.py openspec/changes/derive-authentication-and-session-tokens`, and verify the harness reports no RULE-041 mismatch.

## 5. Integration check

- [ ] 5.1 Run the full authentication suite and the parity harness end to end (`python .derive-spec/parity/harness.py openspec/changes/derive-authentication-and-session-tokens`), and verify every RULE-001, RULE-004, RULE-005 and RULE-041 row is recorded `green` with no harness mismatches.

## Workflow follow-up

- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
