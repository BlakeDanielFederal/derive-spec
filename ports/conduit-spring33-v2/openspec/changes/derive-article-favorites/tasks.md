# Tasks

## 0. Open questions to settle before building

- [x] 0.1 Record a human decision in design.md for the unknown-slug case (RULE-022). Legacy returns a 500; the options are a 404 or keeping the legacy behavior. Verify that design.md Open Questions names the chosen status and that the RULE-022 tests below assert it.
- [x] 0.2 Record a human decision on whether favorite and unfavorite require authentication (RULE-034). Verify that design.md states the decision and that the RULE-034 tests assert the unauthenticated outcome.
- [x] 0.3 Record a decision on whether the data layer also enforces uniqueness of (user, article) favorites (RULE-022 SME question, RULE-029). Verify that design.md states the decision. If uniqueness is required, task 2.3 applies.

## 1. Favorite and unfavorite return the article for the acting user (RULE-022)

- [x] 1.1 Write tests from the tests/test-plan.md rows for RULE-022. They cover "Favorite returns article for acting user" (favorite recorded, `favorited` true), "Unfavorite returns article for acting user" (favorite removed, `favorited` false) and the unknown-slug outcome decided in 0.1. Run them and verify they fail (red).
- [x] 1.2 Implement favorite and unfavorite handling so that each one changes the favorite state and then renders the article with the acting user as the current user. Verify that the RULE-022 tests for both scenarios pass once the model operations from sections 2 and 3 exist.
- [x] 1.3 Implement the unknown-slug handling decided in 0.1 and verify with the unknown-slug test.
- [x] 1.4 Re-run the RULE-022 tests, record each test-plan row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-article-favorites`. Verify that the harness reports no RULE-022 mismatches.

## 2. Favoriting is idempotent (RULE-029)

- [x] 2.1 Write tests from the test-plan rows for RULE-029. They cover "First favorite" (user added, count +1) and "Repeat favorite" (nothing changes, count unchanged). Run them and verify they fail (red).
- [x] 2.2 Implement the domain favorite operation to add the user only if absent. Verify that the first-favorite and repeat-favorite tests pass.
- [x] 2.3 (Skipped: 0.3 adds no data-layer uniqueness, see design.md.) If 0.3 requires it, add a uniqueness guarantee on the user-article association. Verify with a test that a duplicate insert at the data layer is rejected or ignored without raising through the favorite operation. If 0.3 does not require it, skip this task and note that in the test-plan.
- [x] 2.4 Re-run the RULE-029 tests, record each row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-article-favorites`. Verify that the harness reports no RULE-029 mismatches.

## 3. Unfavoriting removes the user's favorite (RULE-030)

- [x] 3.1 Write tests from the test-plan rows for RULE-030. They cover "Unfavorite a favorited article" (user removed, count -1) and "Unfavorite a non-favorited article" (nothing changes). Run them and verify they fail (red).
- [x] 3.2 Implement the domain unfavorite operation to remove the user and do nothing for a non-member. Verify that both RULE-030 tests pass.
- [x] 3.3 Re-run the RULE-030 tests, record each row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-article-favorites`. Verify that the harness reports no RULE-030 mismatches.

## 4. Favorite endpoint accepts favorite and unfavorite by slug (RULE-034)

- [x] 4.1 Write request tests from the test-plan rows for RULE-034. They cover "POST creates favorite" and "DELETE retires favorite" on `/api/articles/:slug/favorite`. They also cover the authentication outcome decided in 0.2 and a check that `/favorite` is never captured by a generic article route. Run them and verify they fail (red).
- [x] 4.2 Declare the POST and DELETE favorite routes with precedence over the generic article routes, or with an unambiguous match. Wire them to the favorite and unfavorite handlers. Verify that the route tests pass and that the routing listing shows both verbs on `/api/articles/:slug/favorite`.
- [x] 4.3 Apply the authentication requirement decided in 0.2 and verify with the unauthenticated-request test.
- [x] 4.4 Re-run the RULE-034 tests, record each row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-article-favorites`. Verify that the harness reports no RULE-034 mismatches.

## 5. Article JSON representation includes favorite data (RULE-002)

- [x] 5.1 Write tests from the test-plan rows for RULE-002. They cover "Current user has favorited" (`favorited` true, `favoritesCount` equals the total, `tagList` has the tag names), "No current user" (`favorited` false) and "Internal identifiers excluded" (no `id` or `user_id`). Run them and verify they fail (red).
- [x] 5.2 Implement article serialization to compute `favorited`, `favoritesCount` and `tagList` at read time and to omit `id` and `user_id`. Verify that all three RULE-002 tests pass.
- [x] 5.3 Re-run the RULE-002 tests, record each row `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-article-favorites`. Verify that the harness reports no RULE-002 mismatches.

## 6. Integration check

- [x] 6.1 Run the full favorites suite and the parity harness end to end: POST favorite, repeat POST, then DELETE, then repeat DELETE, each rendered for the acting user. Verify that `favorited` and `favoritesCount` match the specs after every step and that the harness reports no mismatches across all five rules.

## Workflow follow-up

- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
