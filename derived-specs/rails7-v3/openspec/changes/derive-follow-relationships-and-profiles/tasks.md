# Tasks

Open questions in design.md (self-follow, duplicate rows, profile show with a token, unknown username, feed direction) are not resolved. The tasks below build only the behavior the specs state. They do not add self-follow blocking, uniqueness enforcement, real following status on show, or a 404 for unknown usernames. Each such choice needs a business answer before any task is added for it. Any answer recorded in design.md changes the matching group.

## 1. Follow a user (RULE-021)

- [ ] 1.1 Write tests for the RULE-021 rows in tests/test-plan.md (follow a user not yet followed; follow a user already followed, with no additional follow recorded). Run them and verify they fail (red) because the behavior is not implemented yet.
- [ ] 1.2 Implement idempotent follow: add the target to the current user's followed users only if absent. Verify the "not yet followed" test passes and the target is in the followed users.
- [ ] 1.3 Make the repeat-follow path record no additional link. Verify the "already followed" test passes and the link count for the pair stays at 1 after two calls.
- [ ] 1.4 Add no self-follow guard and no storage uniqueness constraint, and note both as open questions in the code comments or test notes. Verify a test documents the current self-follow behavior without asserting it as intended.
- [ ] 1.5 Re-run the RULE-021 tests and record each row `green` in tests/test-plan.md with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-follow-relationships-and-profiles` and verify it reports no RULE-021 mismatches.

## 2. Unfollow a user (RULE-022)

- [ ] 2.1 Write tests for the RULE-022 rows in tests/test-plan.md (unfollow a followed user; unfollow a user not followed). Run them and verify they fail (red).
- [ ] 2.2 Implement unfollow to remove the follow link between the current user and the target. Verify the "followed user" test passes and no link remains.
- [ ] 2.3 Make unfollow succeed without error when no link existed. Verify the "not followed" test passes with no exception and no link between the pair.
- [ ] 2.4 Re-run the RULE-022 tests and record each row `green` in tests/test-plan.md with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-follow-relationships-and-profiles` and verify it reports no RULE-022 mismatches.

## 3. Profile lookup and follow endpoints (RULE-037)

- [ ] 3.1 Write tests for the RULE-037 rows in tests/test-plan.md (view a profile; view as an authenticated follower; follow through the endpoint; unfollow through the endpoint). Run them and verify they fail (red).
- [ ] 3.2 Implement profile show without authentication, returning username, bio, image and following=false. Verify the "view a profile" test passes.
- [ ] 3.3 Make show return following=false even when the caller is an authenticated follower. Verify the "authenticated follower" test passes with a valid token and an existing follow.
- [ ] 3.4 Implement authenticated follow and unfollow endpoints that resolve the user by username and return username, bio, image and the actual following state after the change. Verify the follow test returns following=true and the unfollow test returns following=false.
- [ ] 3.5 Leave unknown-username handling unspecified. Verify no test asserts a 500 or a 404 for unknown usernames, and record the open question in the test-plan notes.
- [ ] 3.6 Re-run the RULE-037 tests and record each row `green` in tests/test-plan.md with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-follow-relationships-and-profiles` and verify it reports no RULE-037 mismatches.

## 4. Feed of followed users' articles (RULE-031)

- [ ] 4.1 Write a test for the RULE-031 row in tests/test-plan.md (authenticated user requests the feed). It must cover articles whose author is in the user's followers association, newest-first ordering, and no pagination. Run it and verify it fails (red).
- [ ] 4.2 Implement the authenticated feed read, selecting articles whose author is in the current user's followers association, ordered newest first, with no pagination. Verify the test passes: it returns all matching articles in descending creation order, and articles by authors outside the association are excluded.
- [ ] 4.3 Mark the feed as provisional (Low confidence), since whether the followers association holds followed users or followers is unconfirmed. Verify the test-plan row and a code comment both carry the open question, and no test asserts the direction as intended.
- [ ] 4.4 Re-run the RULE-031 test and record the row `green` in tests/test-plan.md with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-follow-relationships-and-profiles` and verify it reports no RULE-031 mismatches.

## Workflow follow-up

- Resolve the design.md Open Questions with the business owner, then update the specs and add tasks for any behavior that changes.
- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
