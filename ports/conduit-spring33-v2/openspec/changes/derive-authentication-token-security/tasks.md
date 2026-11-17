# Tasks

Open questions in design.md were not resolved with the user before drafting. The tasks below therefore do not assume an answer to any of them. Where an answer would change what gets built, the task writes a characterization test, records the observed behavior, and leaves the decision to an SME. These questions cover nil Authorization header handling, whether the login response excludes sensitive fields, an empty signing secret, expiry enforcement, unifying the error key, and the RULE-053 priority.

Every group follows the same order. First write the tests from tests/test-plan.md and see them fail (red). Then implement. Then rerun the tests, record each test-plan row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-authentication-token-security`.

## 1. Login with email and password (RULE-005)

- [x] 1.1 Write tests for the RULE-005 rows in tests/test-plan.md: valid credentials give 200 with a token for the user id plus the user JSON; wrong password gives 401 `{error:'Unauthorized'}`; unknown email gives 401 `{error:'Unauthorized'}` with a body and status identical to the wrong-password response. Run them and verify all fail (red) before any implementation.
- [x] 1.2 Implement login: look up the user by email, authenticate the password, and tolerate a missing user without raising. On success issue a token for the user id through the token component (D1) and return 200 with the token and the user JSON. Otherwise return 401 `{error:'Unauthorized'}` (key `error`, per D6). Verify with the 1.1 tests: the valid-credentials, wrong-password and unknown-email scenarios pass, and the two failure responses are byte-identical.
- [x] 1.3 Add a characterization test that inspects the login response user JSON for password-digest or other sensitive fields. Record the observed fields in tests/test-plan.md and flag the result to an SME. Do not change the serialization in this change. Verify with the test run, whose output lists the serialized keys.
- [x] 1.4 Record the RULE-005 rows `green` with the exact passing command, then run `python .derive-spec/parity/harness.py openspec/changes/derive-authentication-token-security`. Verify the harness reports no RULE-005 mismatch.

## 2. Login endpoint (RULE-053)

- [x] 2.1 Write a routing test that POST /api/auth/login reaches the login behavior, and run it to see it fail (red). Verify the failure is a routing error.
- [x] 2.2 Add the POST /api/auth/login route mapped to the login behavior. Verify with the 2.1 test, which now passes, and with a request test that a valid login at that path returns 200.
- [x] 2.3 Record the RULE-053 rows `green` with the exact passing command, then run the parity harness for this change. Verify there is no RULE-053 mismatch. Note for the SME that the panel questioned this rule's P0 priority.

## 3. Token verification on decode (RULE-006)

- [x] 3.1 Write tests for the RULE-006 rows: a valid unexpired token returns claims readable by string and by symbol key; a token with a wrong signature is rejected and no claims are returned; an expired token is presented. Run them and verify they fail (red).
- [x] 3.2 Implement decode in the token component. It verifies the signature against the application secret, checks the exp claim, and returns the payload claims as an indifferent-access hash. Verify with the 3.1 tests: the valid-token and invalid-signature scenarios pass.
- [x] 3.3 Characterize expiry behavior with a test that decodes an expired token. Record whether it is rejected and which exception is raised, then flag the result to an SME. This settles the panel's concern about overstated expiry enforcement. Verify that the observed outcome is written in tests/test-plan.md.
- [x] 3.4 Record the RULE-006 rows `green` with the exact passing command, then run the parity harness for this change. Verify there is no RULE-006 mismatch.

## 4. Token signing with the application secret (RULE-047)

- [x] 4.1 Write tests for the RULE-047 row: a token issued for a payload verifies against the application secret and does not verify against a different secret. Run them and verify they fail (red).
- [x] 4.2 Implement encode so it signs with the application's secret key base using the token library's default algorithm. Do not name an algorithm (D2). Verify with the 4.1 tests, which now pass.
- [x] 4.3 Add a characterization test for the missing-secret case (nil secret becomes an empty string and nothing raises). Record the observed behavior and flag it to an SME. Do not add startup failure in this change. Verify that the result is recorded in tests/test-plan.md.
- [x] 4.4 Record the RULE-047 rows `green` with the exact passing command, then run the parity harness for this change. Verify there is no RULE-047 mismatch.

## 5. Token lifetime of 48 hours (RULE-048)

- [x] 5.1 Write tests for the RULE-048 rows with a frozen clock: with no explicit expiry, exp equals now plus 48 hours in whole epoch seconds. A caller-supplied expiry overrides the default. An exp already in the payload is overwritten. Run them and verify they fail (red).
- [x] 5.2 Implement the default 48-hour expiry with caller override (D3). Truncate to integer epoch seconds and set exp on the payload. Verify with the 5.1 tests, which now pass.
- [x] 5.3 Record the RULE-048 rows `green` with the exact passing command, then run the parity harness for this change. Verify there is no RULE-048 mismatch.

## 6. Bearer token required for protected endpoints (RULE-042)

- [x] 6.1 Write tests for the RULE-042 rows against a protected endpoint: a valid token for an existing user makes that user the current user and the request proceeds; a malformed or expired token gives 401 `{errors:'Unauthorized'}`; a valid token for a deleted user gives 401 `{errors:'Unauthorized'}`. Run them and verify they fail (red).
- [x] 6.2 Implement deny-by-default enforcement (D5). Read the Authorization header, decode it, and look up the user by user_id. Set the current user on success. Respond 401 `{errors:'Unauthorized'}` (key `errors`, per D6) when the token fails to decode or the user is not found. Verify with the 6.1 tests, which now pass.
- [x] 6.3 Add a characterization test for a request with a missing Authorization header. Record the status returned (401 or 500) and the exception raised, then flag the result to an SME. Do not widen the rescued errors in this change. Verify that the result is recorded in tests/test-plan.md.
- [x] 6.4 Record the RULE-042 rows `green` with the exact passing command, then run the parity harness for this change. Verify there is no RULE-042 mismatch.

## 7. Public endpoints exempt from authentication (RULE-049)

- [x] 7.1 Write tests for the RULE-049 rows: a tag list request without an Authorization header returns all tag names; login, user registration and profile show requests without an Authorization header are not rejected for lack of authentication. Add a test that an unlisted endpoint without a token still gives 401. Run them and verify they fail (red).
- [x] 7.2 Implement the exemptions for login, registration, profile show and tag listing, with tag listing returning all tag names. Verify with the 7.1 tests, which now pass, including the unlisted-endpoint check.
- [ ] 7.3 Record the RULE-049 rows `green` with the exact passing command, then run the parity harness for this change. Verify there is no RULE-049 mismatch.

## Workflow follow-up

- Get SME answers on the open questions in design.md: sensitive login fields, expiry enforcement, nil-header handling, missing-secret acceptability, the RULE-053 priority, and unifying the `error` and `errors` keys.
- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
