# Tasks

Note: design.md lists open questions (data-level uniqueness under concurrent requests, and the exact response status/body for a repeated favorite or an unfavorite with no prior favorite). The specs do not fix either one. Tasks below therefore assert only what the specs require: the article is returned, no duplicate is created, and an unfavorite with no prior favorite changes nothing. They do not assert a specific status code for no-op cases and add no storage-level uniqueness. Resolve these questions with the user or schema owners before adding either.

## 1. Favorite or unfavorite an article by slug (RULE-026)

- [x] 1.1 Write tests from the RULE-026 rows in tests/test-plan.md covering "Favorite an article by slug" and "Unfavorite an article by slug". Each test asserts that the favorite or unfavorite action is applied for the current user and the article found by slug, and that the article is returned. Run them and verify they fail (red).
- [x] 1.2 Implement the request handling that finds the article by slug, applies favorite or unfavorite for the current user, and returns the article. Keep the idempotency decision out of this layer. Verify the 1.1 tests pass.
- [x] 1.3 Add a test that a no-op action (repeated favorite, or unfavorite without a prior favorite) still returns the article and does not error. Do not assert a specific status code. Verify it passes.
- [x] 1.4 Record each RULE-026 row in tests/test-plan.md as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-article-favorites` and verify it reports no RULE-026 divergence.

## 2. Favoriting is idempotent (RULE-031)

- [x] 2.1 Write model tests from the RULE-031 rows in tests/test-plan.md for "First favorite" (the user is added to the favoriting users) and "Duplicate favorite ignored" (the user appears exactly once and no duplicate is created). Run them and verify they fail (red).
- [x] 2.2 Implement the article favorite operation so it adds the user only if not already included. Verify the 2.1 tests pass.
- [x] 2.3 Record each RULE-031 row as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-article-favorites` and verify no RULE-031 divergence.

## 3. Unfavorite removes the user from favoriting users (RULE-032)

- [x] 3.1 Write model tests from the RULE-032 rows in tests/test-plan.md for "Unfavorite an existing favorite" (the user is removed) and "Unfavorite without a prior favorite" (the favoriting users are unchanged, with no error). Run them and verify they fail (red).
- [x] 3.2 Implement the article unfavorite operation so it removes the user from the favoriting users and is a no-op for a non-member. Verify the 3.1 tests pass.
- [x] 3.3 Record each RULE-032 row as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-article-favorites` and verify no RULE-032 divergence.

## 4. Favorite and unfavorite endpoint routes (RULE-036)

- [x] 4.1 Write routing and request tests from the RULE-036 rows in tests/test-plan.md. A POST to `/api/articles/:slug/favorite` must resolve to the favorite operation and create the favorite. A DELETE to the same path must resolve to the unfavorite operation and retire the favorite. Include a precedence check that neither request is handled by the general articles resource routes. Run them and verify they fail (red).
- [x] 4.2 Declare the POST and DELETE favorite routes ahead of the general articles resource routes. Verify the 4.1 routing tests pass, including the precedence check.
- [x] 4.3 Add an end-to-end request test that POSTs twice and then DELETEs twice against the endpoint. Verify the user is in the favoriting users exactly once after the POSTs and absent after the DELETEs, and that the article is returned each time.
- [x] 4.4 Record each RULE-036 row as `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-article-favorites` and verify the harness passes for all four rules.
