# Tasks

These tasks implement the behavior recorded in the spec delta, including the questionable parts: listing returns all comments, deletion is not checked against the article slug, and `following` tests whether the comment author follows the viewer. The Open Questions in design.md (RULE-003, RULE-015, RULE-023, RULE-031, RULE-046) are deferred to SME decisions and do not change what is built here. Correcting any of them is a separate, deliberate change.

Parity harness command for every group: `python .derive-spec/parity/harness.py openspec/changes/derive-article-comments`

## 1. Comment creation attributed to current user (RULE-024)

- [x] 1.1 Write tests for the scenarios Successful creation, Validation failure on creation and Unknown article, using the RULE-024 rows in `tests/test-plan.md`. Also add a test that only `body` is accepted: a payload carrying a user or article identifier must not change the author or article. Run them and verify they fail (red) because the behavior is not implemented yet.
- [x] 1.2 Implement comment creation so the comment is created through the current user, only `body` is permitted, a valid post returns 201, a validation failure returns 422 with the errors, and an unknown article slug returns 404. Verify by running the RULE-024 tests from 1.1 and seeing them pass.
- [x] 1.3 Re-run the RULE-024 tests, mark each RULE-024 row in `tests/test-plan.md` as `green` with the exact command that passed, and run the parity harness. Verify the harness reports no RULE-024 divergence.

## 2. Comment body required on create (RULE-015)

- [x] 2.1 Write tests for the scenarios Blank body on creation and Present body on creation, using the RULE-015 rows in `tests/test-plan.md`. Add a test that records the observed edge case, where an update to a blank body is not rejected by this validation. Run them and verify they fail (red).
- [x] 2.2 Implement a body presence validation that applies on create only. Verify by running the RULE-015 tests and seeing a blank body rejected on create, a non-blank body accepted, and the update case behaving as observed.
- [x] 2.3 Re-run the RULE-015 tests, mark each RULE-015 row `green` with the exact command that passed, and run the parity harness. Verify the harness reports no RULE-015 divergence.

## 3. Comment belongs to user and article (RULE-031)

- [x] 3.1 Write tests for the scenarios Comment without a user and Comment without an article, using the RULE-031 rows in `tests/test-plan.md`. Run them and verify they fail (red).
- [x] 3.2 Implement required associations from a comment to its user and to its article. Make the requirement explicit in the target stack, so it does not depend on an unconfirmed framework default. Verify by running the RULE-031 tests and seeing validation fail when either association is missing.
- [x] 3.3 Document in the test-plan row for RULE-031 how the required-association behavior is enforced in the target configuration, to settle the Open Question about the framework default. Verify that a test fails if the enforcement is removed.
- [x] 3.4 Re-run the RULE-031 tests, mark each RULE-031 row `green` with the exact command that passed, and run the parity harness. Verify the harness reports no RULE-031 divergence.

## 4. Comment listing returns all comments (RULE-046)

- [x] 4.1 Write a test for the scenario Listing comments, using the RULE-046 row in `tests/test-plan.md`. It creates comments on at least two different articles, lists comments for one slug, and expects every comment in the system. Run it and verify it fails (red).
- [x] 4.2 Implement listing so it returns all comments regardless of the article slug. Keep this logic isolated so a later change to article scope is a small edit. Verify by running the RULE-046 test and seeing comments from other articles included.
- [x] 4.3 Re-run the RULE-046 test, mark each RULE-046 row `green` with the exact command that passed, and run the parity harness. Verify the harness reports no RULE-046 divergence.

## 5. Comment deletion limited to own comments (RULE-023)

- [x] 5.1 Write tests for the scenarios Deleting own comment and Deleting another user's comment, using the RULE-023 rows in `tests/test-plan.md`. Assert that the other user's comment still exists and the response is a not-found result. Run them and verify they fail (red).
- [x] 5.2 Implement deletion so the comment is looked up only among the current user's own comments and then destroyed. Do not add an article-slug check and do not add a 401 or 403 response. Verify by running the RULE-023 tests and seeing the own comment destroyed and the other user's comment untouched with a not-found response.
- [x] 5.3 Re-run the RULE-023 tests, mark each RULE-023 row `green` with the exact command that passed, and run the parity harness. Verify the harness reports no RULE-023 divergence.

## 6. Comment JSON with author following flag (RULE-003)

- [x] 6.1 Write tests for the scenarios Following flag computed and Internal identifiers excluded, using the RULE-003 rows in `tests/test-plan.md`. Cover both a true and a false `following` value, where true means the comment author's followed users include the current user. Assert that the output has neither `id` nor `user_id`. Run them and verify they fail (red).
- [x] 6.2 Implement comment serialization to omit `id` and `user_id` and to add `following`, computed from whether the comment author's followed users include the current user. Verify by running the RULE-003 tests and seeing the flag value and the excluded keys match the scenarios.
- [x] 6.3 Re-run the RULE-003 tests, mark each RULE-003 row `green` with the exact command that passed, and run the parity harness. Verify the harness reports no RULE-003 divergence.

## Workflow follow-up

- Get SME answers to the Open Questions in design.md (RULE-003, RULE-015, RULE-023, RULE-031, RULE-046) and record any corrections as separate, deliberate changes.
- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
