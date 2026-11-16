# Tasks

Scope note: self-follow and unknown-username handling are open questions in design.md (D4). No task asserts either outcome, and the tests must not either. If an SME answer changes what gets built, update the specs and these tasks together.

## 1. Follow adds target once and unfollow removes target (RULE-034)

- [x] 1.1 Write tests from the tests/test-plan.md rows for RULE-034 (first follow adds the target, repeated follow is ignored, unfollow removes the target, membership check). Run them and verify they all fail (red) for the expected reason.
- [x] 1.2 Implement the follow, unfollow and membership operations in the user domain, backed by a follower/following relationship store. A repeated follow must create no duplicate. Verify with the first-follow and repeated-follow tests: the followed set has exactly one entry for the target and the membership check returns true.
- [x] 1.3 Verify unfollow removes the target and the membership check returns false, using the unfollow test.
- [x] 1.4 Re-run the RULE-034 tests and record each test-plan row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-profiles-and-following` and verify it reports no RULE-034 divergence.

## 2. Profile follow and unfollow change the relationship and report status (RULE-028)

- [x] 2.1 Write tests from the tests/test-plan.md rows for RULE-028 (follow via username, unfollow via username). Run them and verify they fail (red). Do not add cases for self-follow or unknown username.
- [x] 2.2 Implement the profile follow and unfollow actions. They resolve the target by username, delegate to the user-domain operations from group 1, and return the following status computed from the stored relationship. Verify with the follow test: the relationship exists afterwards and the response reports following true.
- [x] 2.3 Verify with the unfollow test that the relationship is removed and the response reports following false, read back from stored state.
- [x] 2.4 Re-run the RULE-028 tests and record each row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-profiles-and-following` and verify it reports no RULE-028 divergence.

## 3. Follow and unfollow are exposed as POST and DELETE on the profile follow address (RULE-037)

- [x] 3.1 Write address-level tests from the tests/test-plan.md rows for RULE-037. They send an authenticated POST and DELETE to /api/profiles/:username/follow for an existing username, and check that no extra /profiles path segment is needed. Run them and verify they fail (red).
- [x] 3.2 Add the POST and DELETE routes at /api/profiles/:username/follow, mapped to the profile follow and unfollow actions. Verify with the POST test that the relationship is created, and with the DELETE test that it is removed.
- [x] 3.3 Re-run the RULE-037 tests and record each row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-profiles-and-following` and verify it reports no RULE-037 divergence.

## 4. Public profile view always reports not following (RULE-068)

- [x] 4.1 Write tests from the tests/test-plan.md rows for RULE-068 (anonymous viewer, authenticated follower views the profile). Run them and verify they fail (red).
- [x] 4.2 Implement the public profile view without loading the viewer, so it returns the profile with following false. Verify with the anonymous test that following is false.
- [x] 4.3 Verify with the authenticated-follower test that following is still false, matching the observed legacy behavior. Do not change this to the real status unless the SME decides otherwise.
- [x] 4.4 Re-run the RULE-068 tests and record each row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-profiles-and-following` and verify it reports no RULE-068 divergence.

## 5. Integration check

- [x] 5.1 Run the full following test suite and the parity harness (`python .derive-spec/parity/harness.py openspec/changes/derive-profiles-and-following`). Verify that a follow, then a repeated follow, then an unfollow through the HTTP address leave the expected stored relationships, and that the public profile view stays false throughout.

## Workflow follow-up

- Get the SME answers on self-follow, unknown username and the public profile following flag, then update the specs and tasks together.
- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
