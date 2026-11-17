# Tasks

Open questions in design.md (RULE-029 current-password check, RULE-033 cleanup scope, RULE-056 email exposure) are not resolved in this draft. Each affected group starts with a decision task. These tasks implement the legacy behavior stated in the specs and do not assume an answer to any open question. If a decision changes a requirement, update the spec and these tasks before continuing.

## 1. User registration (RULE-008)

- [x] 1.1 Write tests for the RULE-008 scenarios listed in tests/test-plan.md: (a) registration with invalid values returns 422 with the validation errors and persists nothing, (b) registration with username, email and password, optionally image and bio, creates the account with those values, (c) any other submitted attribute is ignored and not stored. Run them and verify they all fail (red).
- [x] 1.2 Implement registration with an allow-list of username, email, password, image and bio (D1). Validation stays in the account data rules, and the operation returns 422 with the errors when it fails (D2). Verify that the registration tests from 1.1 pass.
- [x] 1.3 Re-run the RULE-008 tests. Record each tests/test-plan.md row as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-user-account-management` and verify it reports no RULE-008 mismatches.

## 2. Update own account (RULE-029)

- [x] 2.1 Get a recorded human decision on the RULE-029 open question (whether self-update must require the current password, or keep legacy behavior). Verify the decision is written in design.md. If it adds a requirement, verify the spec delta and tests/test-plan.md are updated before 2.2.
- [x] 2.2 Write tests for the RULE-029 scenarios listed in tests/test-plan.md: (a) an authenticated user's update that fails validation returns 422 with the errors and changes nothing, (b) an update that passes validation changes the user's own account, (c) the target account comes only from the authenticated context and a client-supplied identifier is ignored. Run them and verify they all fail (red).
- [x] 2.3 Implement self-update acting only on the authenticated user (D3). Validation is owned by the account data rules and failures use the same 422 path as registration (D2). Verify that the tests from 2.2 pass.
- [x] 2.4 Re-run the RULE-029 tests. Record each tests/test-plan.md row as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-user-account-management` and verify it reports no RULE-029 mismatches.

## 3. Deleting a user deletes their articles and comments (RULE-033)

- [x] 3.1 Get a recorded human decision on the RULE-033 open question. It covers comments by other users on a deleted user's articles, tag, favorite and follow join rows, and confirmation that the cascade lines match the Given/When/Then. Verify that the decision and the legacy schema and constraint check are written in design.md. If the decision adds a requirement, verify the spec delta and tests/test-plan.md are updated before 3.2.
- [x] 3.2 Write tests for the RULE-033 scenarios listed in tests/test-plan.md: (a) destroying a user who has articles and comments destroys all of them, (b) the records are destroyed through the object lifecycle so their callbacks run (D4). Run them and verify they all fail (red).
- [x] 3.3 Implement the deletion cascade so that destroying a user destroys their articles and comments one record at a time with callbacks (D4). Do not add cleanup beyond what 3.1 decided. Verify that the tests from 3.2 pass.
- [x] 3.4 Re-run the RULE-033 tests. Record each tests/test-plan.md row as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-user-account-management` and verify it reports no RULE-033 mismatches.

## 4. User public representation limited to safe fields (RULE-056)

- [x] 4.1 Get a recorded human confirmation that exposing email in the public representation is intended. Verify the answer is written in design.md. If email must be removed, verify the spec delta and tests/test-plan.md are updated before 4.2.
- [x] 4.2 Write tests for the RULE-056 scenario listed in tests/test-plan.md: a serialized user contains exactly email, username, bio and image and no other attribute, including the password and any internal attributes. Also cover the responses from registration and self-update that include a user. Run them and verify they all fail (red).
- [x] 4.3 Implement the representation once, on the user itself, as an allow-list of email, username, bio and image (D5), and make every response that includes a user use it. Verify that the tests from 4.2 pass.
- [x] 4.4 Re-run the RULE-056 tests. Record each tests/test-plan.md row as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-user-account-management` and verify it reports no RULE-056 mismatches.
