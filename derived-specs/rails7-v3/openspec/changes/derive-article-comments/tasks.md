# Tasks

Open questions in design.md (location route, not-found mapping, authentication, delete status, listing scope, following direction) are not resolved here. Per design D1, each task implements the legacy behavior as specified. Where a behavior depends on an unconfirmed assumption, the task asserts only what the spec states. A product decision on any open question must be made before the matching task is changed to anything else.

## 1. Comment creation outcome (RULE-007)

- [ ] 1.1 Write tests for the RULE-007 rows in tests/test-plan.md (saved comment returns 201 with a location and the comment JSON; unsaveable comment returns 422 with validation errors; non-body fields are ignored when building the comment), run them, and verify they fail (red) before any implementation.
- [ ] 1.2 Implement comment creation so a successful save returns 201 with a location and the comment JSON, a failed save returns 422 with the validation errors, and only the body is accepted from the request. Verify with the 201, 422 and only-body tests from 1.1.
- [ ] 1.3 Re-run the RULE-007 tests, record each test-plan row as `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-article-comments`. Verify that the tests pass and the harness reports no RULE-007 mismatch.

## 2. Article must exist for comment actions (RULE-008)

- [ ] 2.1 Write tests for the RULE-008 rows in tests/test-plan.md (unknown slug ends in a not-found outcome and performs no comment action; known slug proceeds) for create, list and delete, run them, and verify they fail (red).
- [ ] 2.2 Implement the article-by-slug precondition for every comment action so a missing article stops the request with a not-found outcome and an existing article lets the action proceed. Do not fix the HTTP mapping beyond "not found". Verify with the unknown-slug and known-slug tests from 2.1.
- [ ] 2.3 Re-run the RULE-008 tests, record each test-plan row as `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-article-comments`. Verify that the tests pass and the harness reports no RULE-008 mismatch.

## 3. Only the author can delete a comment (RULE-028)

- [ ] 3.1 Write tests for the RULE-028 rows in tests/test-plan.md (author deletes own comment: it is permanently removed and no body is returned; own comment deleted through a different existing article's URL is still removed; another user's comment is not deletable by the requester), run them, and verify they fail (red).
- [ ] 3.2 Implement hard deletion limited to the requester's own comments, with no soft-delete flag, no response body, and no constraint from the article slug. Verify with the own-comment, other-article-URL and no-body tests from 3.1, and confirm the record is gone from storage.
- [ ] 3.3 Re-run the RULE-028 tests, record each test-plan row as `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-article-comments`. Verify that the tests pass and the harness reports no RULE-028 mismatch.

## 4. Comment listing is unscoped (RULE-035)

- [ ] 4.1 Write tests for the RULE-035 rows in tests/test-plan.md (listing for an existing article returns all comments under the key `comments`, including comments on other articles; listed comments carry no author or following details), run them, and verify they fail (red).
- [ ] 4.2 Implement the listing to return all comments under `comments` without filtering by article, rendering each comment without author and following details. Verify with the unscoped-listing and no-author-details tests from 4.1.
- [ ] 4.3 Re-run the RULE-035 tests, record each test-plan row as `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-article-comments`. Verify that the tests pass and the harness reports no RULE-035 mismatch.

## 5. Comment authorship stamped from the current user (RULE-036)

- [ ] 5.1 Write tests for the RULE-036 rows in tests/test-plan.md (a created comment is attached to the article found by slug and its author is the current user; a client-supplied user id for another user is ignored), run them, and verify they fail (red).
- [ ] 5.2 Implement authorship so the author is always the current user and the comment is attached to the article found by slug, ignoring any client-supplied author. Verify with the author-set and client-author-ignored tests from 5.1.
- [ ] 5.3 Re-run the RULE-036 tests, record each test-plan row as `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-article-comments`. Verify that the tests pass and the harness reports no RULE-036 mismatch.

## 6. Comment JSON hides ids and adds author and following flag (RULE-045)

- [ ] 6.1 Write tests for the RULE-045 rows in tests/test-plan.md (serialization with a current user omits the id and user id and includes author and following; following is true when the author's following list includes the current user; following is false with no current user), run them, and verify they fail (red).
- [ ] 6.2 Implement the comment representation exactly as specified: exclude the id and user id, include the author, and compute the following flag from the author's following list containing the current user, which is false with no current user. Do not reverse the direction. Verify with the three serialization tests from 6.1.
- [ ] 6.3 Re-run the RULE-045 tests, record each test-plan row as `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-article-comments`. Verify that the tests pass and the harness reports no RULE-045 mismatch.
