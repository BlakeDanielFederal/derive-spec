# Tasks

Open Questions in design.md (password required on every update, missing `errors` wrapper on update failures, no delete-user trigger, sign-up priority, no token at sign-up) do not change what gets built. The design keeps the legacy behavior until an SME decides, so these tasks implement that behavior as written. Each group's tests come from the matching rows in `tests/test-plan.md`.

## 1. Unauthenticated sign-up (RULE-038)

- [ ] 1.1 Write tests for the RULE-038 rows in `tests/test-plan.md`: valid payload gives 201 with the user under a root key (public fields only) and a location; invalid payload gives 422 with an `errors` payload; missing user payload gives 400. Run them and verify they fail (red).
- [ ] 1.2 Implement the unauthenticated sign-up endpoint. It accepts only username, email, password, image and bio, and returns no token. Success returns 201 with the user and a location. Validation failure returns 422 with `{errors}`. A missing user payload returns 400. Render the user through the shared public user serializer (RULE-039, group 4). If that serializer is not yet present, add it first. Verify with the 201, 422 and 400 scenario tests.
- [ ] 1.3 Re-run the RULE-038 tests, record each row `green` in `tests/test-plan.md` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-user-accounts-and-profiles`. Verify the harness reports no RULE-038 mismatch.

## 2. Current user view (RULE-043)

- [ ] 2.1 Write tests for the RULE-043 rows in `tests/test-plan.md`: a valid token returns the caller's email, username, bio and image and nothing else. Run them and verify they fail (red).
- [ ] 2.2 Implement the current-user endpoint, using the authenticated user supplied by the authentication capability and the shared public user serializer. Verify with the valid-token scenario test.
- [ ] 2.3 Re-run the RULE-043 tests, record each row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-user-accounts-and-profiles`. Verify the harness reports no RULE-043 mismatch.

## 3. Update own profile (RULE-016)

- [ ] 3.1 Write tests for the RULE-016 rows in `tests/test-plan.md`: valid update gives 200 with the updated user; invalid update gives 422 with the validation errors; the route takes no user id and the update changes only the caller's own account (another user's record is unchanged). Add a test that an update without a password fails validation (preserved legacy behavior). Add a test that the 422 body has no `errors` wrapper (preserved legacy behavior). Run them and verify they fail (red).
- [ ] 3.2 Implement the profile update. The target is taken from the authenticated identity with no id parameter. Success returns 200 with the updated user. Failure returns 422 with the errors, unwrapped as in the legacy behavior. Keep the password-presence validation in one isolated place so it can be relaxed later. Verify with the 200, 422 and own-account-only scenario tests.
- [ ] 3.3 Document in the API docs that update requires a password and returns unwrapped errors (pending SME confirmation). Verify the doc text matches the tests from 3.1.
- [ ] 3.4 Re-run the RULE-016 tests, record each row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-user-accounts-and-profiles`. Verify the harness reports no RULE-016 mismatch.

## 4. Public user serialization (RULE-039)

- [ ] 4.1 Write tests for the RULE-039 rows in `tests/test-plan.md`: serializing a user to JSON yields exactly email, username, bio and image, and never the password or digest. Run them and verify they fail (red).
- [ ] 4.2 Implement the single user-level JSON serializer that outputs only email, username, bio and image. Confirm sign-up, current-user and update all reuse it. Verify with the serialization test and the response-shape assertions from groups 1 to 3.
- [ ] 4.3 Re-run the RULE-039 tests, record each row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-user-accounts-and-profiles`. Verify the harness reports no RULE-039 mismatch.

## 5. Cascade deletion of user content (RULE-020)

- [ ] 5.1 Write record-level tests for the RULE-020 rows in `tests/test-plan.md`: destroying a user destroys their articles and comments, and removes their follower join rows. Run them and verify they fail (red).
- [ ] 5.2 Implement the cascade on the user record's destroy operation. Articles and comments are destroyed, follower join rows are removed by the many-to-many association, and the whole cascade runs in one transaction. Add no delete endpoint. Verify with the record-level destroy tests and a check that no new route was added.
- [ ] 5.3 Re-run the RULE-020 tests, record each row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-user-accounts-and-profiles`. Verify the harness reports no RULE-020 mismatch.

## 6. Integration check

- [ ] 6.1 Run the full identity/user-accounts suite end to end (sign-up, then log in, then current user, then update) and run the parity harness for this change. Verify all rows in `tests/test-plan.md` are `green` and the harness reports no mismatches.

## Workflow follow-up

- Resolve the design.md Open Questions with an SME and revise the specs if any behavior changes.
- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
