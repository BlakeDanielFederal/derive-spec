# Tasks

The open questions in design.md (RULE-003 direction of `following`, RULE-024 article membership, RULE-052 listing scope) do not change what is built here. The spec records the observed behavior and these tasks implement exactly that. Any correction needs an SME answer and a spec update first.

## 1. Comment creation attributed to current user (RULE-027)

- [ ] 1.1 Write the tests for the RULE-027 rows in `tests/test-plan.md` (successful creation returns 201 with the created comment attributed to the current user; a client-supplied user id is ignored). Run them and verify they fail (red) before any implementation.
- [ ] 1.2 Implement comment creation: look up the article by slug, accept only the body from the client, set the author to the current user server-side, and respond 201 with the created comment. Verify with the "Successful creation" and "Client-supplied author ignored" scenario tests.
- [ ] 1.3 Re-run the RULE-027 tests and record each row in `tests/test-plan.md` as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-comments` and verify it reports no RULE-027 mismatch.

## 2. Users delete only their own comments (RULE-024)

- [ ] 2.1 Write the tests for the RULE-024 rows in `tests/test-plan.md` (deleting an own comment destroys it; deleting another user's comment id is treated as not found and the comment remains). Run them and verify they fail (red) before any implementation.
- [ ] 2.2 Implement deletion by looking the comment up only among the current user's own comments, so a foreign or unknown id is treated as not found. Do not add an article-membership check. Verify with the "Deleting own comment" and "Deleting another user's comment" scenario tests, including an assertion that the foreign comment still exists.
- [ ] 2.3 Re-run the RULE-024 tests and record each row as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-comments` and verify it reports no RULE-024 mismatch.

## 3. Comment list returns all comments (RULE-052)

- [ ] 3.1 Write the test for the RULE-052 row in `tests/test-plan.md` (comments exist on several articles; a list request for one article slug returns the comments from all articles). Run it and verify it fails (red) before any implementation.
- [ ] 3.2 Implement listing as observed: return all comments from all articles regardless of the requested slug, and leave per-article scoping out until an SME confirms it. Verify with the "List requested for an article" scenario test.
- [ ] 3.3 Re-run the RULE-052 test and record the row as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-comments` and verify it reports no RULE-052 mismatch.

## 4. Comment representation with author and following flag (RULE-003)

- [ ] 4.1 Write the tests for the RULE-003 rows in `tests/test-plan.md` (id and user_id omitted, author and following present; following is true when the comment author's following list includes the viewer; following is false with no viewer). Run them and verify they fail (red) before any implementation.
- [ ] 4.2 Implement the comment representation: omit the comment id and the author's user id, nest the author as a user, and compute `following` as whether the comment author's following list includes the current user, with false when there is no current user. Keep this logic isolated in the representation so a later direction fix is a single change. Verify with the "Representation fields", "Following when the author's following list includes the viewer" and "No viewer" scenario tests.
- [ ] 4.3 Re-run the RULE-003 tests and record each row as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-comments` and verify it reports no RULE-003 mismatch.
