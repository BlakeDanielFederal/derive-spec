# Tasks

## 1. Favorite an article idempotently (RULE-018)

- [x] 1.1 Write tests for the RULE-018 rows in `tests/test-plan.md`: first-time favorite, repeated favorite (user appears exactly once), and author favoriting their own article. Run them and verify all fail (red) because favorite is not implemented yet. — Done; the code already existed, so these went green on the first run (see verify.md).
- [x] 1.2 Add a persistence-level uniqueness constraint on the (article, user) pair, as design.md's Risks section requires. Verify with a test that inserting a duplicate pair is rejected by the store. — Bent: no unique constraint. The legacy schema (and the setup change, RULE-023) keeps `articles_users` without a unique pair, and stored rows/schema follow legacy. Idempotency comes from set-add plus a row lock on the article (`findBySlugForUpdate`, SELECT ... FOR UPDATE); see verify.md.
- [x] 1.3 Implement favorite as set-add semantics: add the user unless already included, with no author restriction. Verify the first-time, repeated and author scenarios pass.
- [x] 1.4 Add a test that two concurrent favorites by the same user leave exactly one entry. Verify it passes. — `FavoriteConcurrencyIntegrationTest`: red first (8 rows), green after the row lock.
- [x] 1.5 Re-run the RULE-018 tests, record each row in `tests/test-plan.md` as `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-article-favorites`. Verify the harness reports no RULE-018 mismatch.

## 2. Unfavorite an article (RULE-019)

- [x] 2.1 Write tests for the RULE-019 rows in `tests/test-plan.md`: unfavorite a favorited article, and unfavorite a never-favorited article (no error, users unchanged). Run them and verify they fail (red). — Done; green on the first run (code existed).
- [x] 2.2 Implement unfavorite as set-remove semantics that tolerate absence. Verify the favorited scenario removes the user and the never-favorited scenario raises no error and leaves the set unchanged.
- [x] 2.3 Re-run the RULE-019 tests, record each row as `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-article-favorites`. Verify the harness reports no RULE-019 mismatch.

## 3. Favorites count and favorited flag in article output (RULE-003)

- [x] 3.1 Write tests for the RULE-003 rows in `tests/test-plan.md`: viewer has favorited (count 3, true), viewer has not (count 2, false), no current user (false, count correct), and tagList present with id and user_id omitted. Run them and verify they fail (red). — Done; green on the first run (code existed).
- [x] 3.2 Make the viewer an explicit input of article rendering that accepts an absent viewer, as design.md Decision 3 requires. Verify a render with no viewer returns `favorited: false` and does not error.
- [x] 3.3 Implement favoritesCount as the number of favoriting users and favorited as true only when the viewer is among them. Verify the viewer-favorited, viewer-not-favorited and no-current-user scenarios pass.
- [x] 3.4 Output tagList as the tag names and omit id and user_id from the same article output. Verify the tag list and omitted identifiers scenario passes.
- [x] 3.5 Add a test that favoriting then unfavoriting through RULE-018 and RULE-019 changes favoritesCount and favorited in the rendered output accordingly. Verify it passes.
- [x] 3.6 Re-run the RULE-003 tests, record each row as `green` with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-article-favorites`. Verify the harness reports no RULE-003 mismatch.

## Workflow follow-up

- Open questions in design.md still need an SME decision. They cover whether callers always pass the viewer, whether the join store already enforces uniqueness, performance expectations for article lists, and whether any consumer depends on the return values of favorite and unfavorite. Resolve them before archive. If an answer changes what gets built, update the affected group above.
- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
