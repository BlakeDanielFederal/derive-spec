# Tasks

## 1. Registration creates a user (RULE-027)

- [x] 1.1 Write tests for the RULE-027 rows in tests/test-plan.md (valid registration returns 201 with the user; invalid registration returns 422 with `{errors}`; only username, email, password, image and bio are accepted). Run them and verify they fail (red).
- [x] 1.2 Implement registration as a thin pass-through over model validation (D1), permitting only username, email, password, image and bio. Verify the valid-registration test returns 201 with the saved user and the invalid-registration test returns 422 with the errors.
- [x] 1.3 Re-run the RULE-027 tests, record each test-plan row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-user-accounts`. Verify the tests and the harness both pass.

## 2. Email and username are unique on create (RULE-016)

- [x] 2.1 Write tests for the RULE-016 rows (duplicate email on create fails validation; duplicate username on create fails validation; no user is persisted). Add a test that documents the legacy behavior of no uniqueness check on update and case-sensitive comparison. Run them and verify they fail (red).
- [x] 2.2 Implement uniqueness validation for email and username scoped to create only, case-sensitive (D2). Verify both duplicate scenarios fail validation and that no record is created.
- [x] 2.3 Re-run the RULE-016 tests, record each row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-user-accounts`. Verify the tests and the harness both pass.

## 3. Current user view and self-update (RULE-026)

- [x] 3.1 Before implementing, confirm with the user or an SME the spec-affecting open question in design.md: should PUT without a password return 422 `{"password":["can't be blank"]}`? Default to the legacy contract in D4 until answered. Verify the answer is recorded in design.md, or that the default is explicitly noted there.
- [x] 3.2 Write tests for the RULE-026 rows (view returns the current user; valid self-update is saved and returned; invalid update returns 422 with the errors; only the caller's own account changes; the PUT-without-password case per 3.1). Run them and verify they fail (red).
- [x] 3.3 Implement the current-user read and the self-update, acting only on the authenticated user with no id parameter (D3) and permitting username, email, password, image and bio. Verify the view, success, 422 and no-editing-others tests pass.
- [x] 3.4 Re-run the RULE-026 tests, record each row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-user-accounts`. Verify the tests and the harness both pass.

## 4. User representation exposes only public profile fields (RULE-050)

- [x] 4.1 Write a test for the RULE-050 row asserting a serialized user has exactly the keys email, username, bio and image (no password digest, no id). Run it and verify it fails (red).
- [x] 4.2 Implement the serialization as a whitelist of email, username, bio and image (D6). Verify the serialization test passes.
- [x] 4.3 Re-run the RULE-050 test, record the row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-user-accounts`. Verify the test and the harness both pass.

## 5. Registration and profile lookup are the only public user operations (RULE-054)

- [x] 5.1 Write routing tests for the RULE-054 rows (POST /api/users reaches registration; GET /api/users/:id reaches show; DELETE /api/users/:id and other actions are not routed). Run them and verify they fail (red).
- [x] 5.2 Implement the routes for POST /api/users and GET /api/users/:id only (D5). Verify the routing tests pass, including that the unrouted actions fail to route.
- [x] 5.3 Re-run the RULE-054 tests, record each row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-user-accounts`. Verify the tests and the harness both pass.

## 6. Current user is read and updated through /api/user (RULE-055)

- [x] 6.1 Write routing tests for the RULE-055 rows (GET /api/user reaches current-user read; PUT /api/user reaches current-user update; PATCH /api/user is not routed). Run them and verify they fail (red).
- [x] 6.2 Implement the routes for GET /api/user and PUT /api/user only (D5). Verify the routing tests pass, including that PATCH is not routed.
- [x] 6.3 Re-run the RULE-055 tests, record each row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-user-accounts`. Verify the tests and the harness both pass.

## 7. Deleting a user deletes their articles and comments (RULE-020)

- [x] 7.1 Write tests for the RULE-020 row: destroying a user who has articles and comments leaves none of those records. Add cases with followers and with other users' comments on the destroyed articles, to document the current behavior. Run them and verify they fail (red).
- [x] 7.2 Implement the application-level cascade so that destroying a user destroys their articles and comments (D7). Do not add cleanup that the spec does not assert, such as other users' comments or follower rows. Verify the destroy test passes without a foreign-key error.
- [x] 7.3 Re-run the RULE-020 tests, record each row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-user-accounts`. Verify the tests and the harness both pass.

## 8. Deletion is constrained by foreign keys and has no soft delete (RULE-039)

- [x] 8.1 Write schema-level tests for the RULE-039 rows: deleting a user or article at the database level while dependent articles or comments exist is blocked by the foreign keys; join rows in articles_tags, articles_users and followers remain after deletion; there is no status or deleted_at column on users or articles. Run them and verify they fail (red).
- [x] 8.2 Implement the schema with foreign keys on articles and comments, with no cascade. Leave the join tables unconstrained and add no soft-delete columns (D7). Verify the schema tests pass.
- [x] 8.3 Re-run the RULE-039 tests, record each row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-user-accounts`. Verify the tests and the harness both pass.

## 9. Integration check

- [ ] 9.1 Run the full user-accounts flow end to end: register, read the account, update the account, then destroy the user with articles, comments and followers. Verify it completes with the documented statuses and no foreign-key errors, and that `python .derive-spec/parity/harness.py openspec/changes/derive-user-accounts` passes.

## Workflow follow-up

- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
