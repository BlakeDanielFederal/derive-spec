# Tasks

## 1. Open questions (before building)

- [ ] 1.1 Get SME answers on the four design.md Open Questions: following on show for a logged-in viewer, unknown username response, and self-follow for both RULE-025 and RULE-032. Record each answer in design.md. Verify that no Open Question is left unanswered and that every answer that changes behavior has a matching spec scenario added or updated before the groups below are built.
- [ ] 1.2 Check that the specs state only verified behavior. This means show reports following as false, and the 500 on an unknown username and self-follow are not written as contracts. Verify by reading the spec delta and finding no SHALL text for those quirks unless task 1.1 decided otherwise.

## 2. Profile view, follow and unfollow responses (RULE-025)

- [ ] 2.1 Write tests from the tests/test-plan.md rows for the "View a profile", "Follow a profile" and "Unfollow a profile" scenarios. They assert that the response contains username, bio, image and following, that show reports following as false, and that follow and unfollow return the current following status. Run them and verify they fail (red).
- [ ] 2.2 Implement the profile view by username and the follow and unfollow handlers. The handlers resolve the username, delegate to the user relationship operations and return the profile fields with the current status from the follow check. Verify with the show scenario test (username, bio, image, following:false) passing.
- [ ] 2.3 Re-run the RULE-025 tests once groups 3, 4 and 7 are in place, because the follow and unfollow responses depend on them. Record each test-plan row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-profiles-following` and verify it reports no RULE-025 divergence.

## 3. Follow is idempotent (RULE-032)

- [ ] 3.1 Write tests from the test-plan rows for "Follow a new user" and "Follow twice". Run them and verify they fail (red).
- [ ] 3.2 Implement follow on the user so that B is added to A's following only if not already present. Verify that the "Follow a new user" test passes and that the "Follow twice" test finds B once in A's following.
- [ ] 3.3 Re-run the tests. Record each row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-profiles-following` and verify it passes for RULE-032.

## 4. Unfollow removes the relationship (RULE-033)

- [ ] 4.1 Write the test from the test-plan row for "Unfollow a followed user". Run it and verify it fails (red).
- [ ] 4.2 Implement unfollow on the user to remove the relationship. Verify that after A follows B and then unfollows B, B is not in A's following.
- [ ] 4.3 Re-run the test. Record the row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-profiles-following` and verify it passes for RULE-033.

## 5. Profile routes keyed by username (RULE-035)

- [ ] 5.1 Write route tests from the test-plan rows for "GET profile route", "POST follow route" and "DELETE follow route". Run them and verify they fail (red).
- [ ] 5.2 Add GET /api/profiles/:username for show, POST /api/profiles/:username/follow for follow, and DELETE /api/profiles/:username/follow for unfollow. Verify that each route test reaches the matching action.
- [ ] 5.3 Re-run the route tests. Record each row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-profiles-following` and verify it passes for RULE-035.

## 6. Follow check (RULE-059)

- [ ] 6.1 Write tests from the test-plan rows for "User follows another" (true) and "User does not follow another" (false). Run them and verify they fail (red).
- [ ] 6.2 Implement the follow check as whether the other user is in the first user's following. Verify that both scenario tests pass.
- [ ] 6.3 Re-run the tests. Record each row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-profiles-following` and verify it passes for RULE-059.

## 7. Documentation

- [ ] 7.1 Document the three profile routes, the returned fields (username, bio, image, following) and the decisions from task 1.1 in the change's docs. Verify by running each documented request against the built service and getting the documented response.

## Workflow follow-up

- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
