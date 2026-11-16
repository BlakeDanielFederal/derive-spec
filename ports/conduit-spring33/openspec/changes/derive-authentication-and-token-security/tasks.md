# Tasks

Scope note: these tasks reproduce the legacy behavior exactly as the specs state it. Open Questions in design.md (algorithm pinning, strict `Bearer` parsing, which callers may supply an expiry, and the exemption list) are not resolved here. Any answer that changes behavior needs a design update and new tasks before it is built.

## 1. Login rejects unknown email or wrong password (RULE-006)

- [x] 1.1 Write tests from the RULE-006 rows in `tests/test-plan.md` for the unknown-email and wrong-password scenarios. Assert 401 with body `{error: 'Unauthorized'}` and that both bodies are identical. Run them and verify they fail (red).
- [x] 1.2 Implement login with email and password. When the user is not found or password authentication fails, return 401 `{error: 'Unauthorized'}`, using the same code path for both so the responses cannot differ. Verify an unknown email does not raise an error.
- [x] 1.3 Re-run the RULE-006 tests and verify they pass (green). Record each `tests/test-plan.md` row as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-authentication-and-token-security` and verify it reports no RULE-006 mismatch.

## 2. Token signature and expiry verification (RULE-007)

- [x] 2.1 Write tests from the RULE-007 rows in `tests/test-plan.md` for the valid, tampered and expired token scenarios. Assert that a valid token returns claims readable by string and symbol keys. Assert that a bad signature and a past expiry are not accepted. Run them and verify they fail (red).
- [x] 2.2 Implement token decoding. Verify the signature with the secret key, check the expiry claim, return only the payload, and expose it as an indifferent-access hash. Do not add algorithm pinning, since that is an open question. Verify with the RULE-007 tests.
- [x] 2.3 Re-run the RULE-007 tests and verify they pass (green). Record each row as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-authentication-and-token-security` and verify it reports no RULE-007 mismatch.

## 3. Bearer token required for API access (RULE-046)

- [x] 3.1 Write tests from the RULE-046 rows in `tests/test-plan.md` for the missing header, invalid token, deleted user and any-scheme-prefix scenarios. Assert 401 `{errors: 'Unauthorized'}` for the three failure cases. Assert that a valid token after any scheme prefix is accepted. Run them and verify they fail (red).
- [x] 3.2 Implement the default-on authorization step for all controllers. Take the token from the last space-separated segment of the Authorization header and pass nil when the header is missing. Map token decode errors and a missing user record to 401 `{errors: 'Unauthorized'}`. Verify with the RULE-046 tests, including that the user lookup runs on every request.
- [x] 3.3 Re-run the RULE-046 tests and verify they pass (green). Record each row as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-authentication-and-token-security` and verify it reports no RULE-046 mismatch. Also verify that expired-token and bad-signature requests take the same 401 path, which covers the RULE-007 open question about exception handling.

## 4. Token expiry window (RULE-053)

- [x] 4.1 Write tests from the RULE-053 rows in `tests/test-plan.md` for the default and explicit expiry scenarios. Assert that the default `exp` is 48 hours from issue as integer epoch seconds, with fractions truncated. Assert that a caller-supplied expiry overrides the default. Run them and verify they fail (red).
- [x] 4.2 Implement token encoding. Set `exp` to the integer epoch seconds of the expiry (default 48 hours from now), sign the payload with the secret key using the library default algorithm, and keep the legacy behavior that the caller's payload gains an `exp` key. Verify with the RULE-053 tests, including a round trip through the RULE-007 decode.
- [x] 4.3 Re-run the RULE-053 tests and verify they pass (green). Record each row as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-authentication-and-token-security` and verify it reports no RULE-053 mismatch.

## 5. Public endpoints exempt from authentication (RULE-054)

- [x] 5.1 Write tests from the RULE-054 rows in `tests/test-plan.md`. Without a token, assert that login, tag listing, profile viewing and user registration are processed. Assert that article listing, article viewing and comment listing return 401 `{errors: 'Unauthorized'}`. Run them and verify they fail (red).
- [x] 5.2 Implement the per-controller authorization opt-out for exactly login, tags index, profiles show and users create. All other endpoints stay protected by default. Verify with the RULE-054 tests, and verify that a newly added controller without an opt-out rejects unauthenticated requests.
- [x] 5.3 Re-run the RULE-054 tests and verify they pass (green). Record each row as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-authentication-and-token-security` and verify it reports no RULE-054 mismatch.
