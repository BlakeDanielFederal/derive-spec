# Tasks

Notes: These tasks build the legacy behavior as the contract. The open questions in design.md (articlesCount semantics, default page limit, feed direction, author email exposure, filter-name typo, collation) do not change what is built here. Do not "fix" them while implementing. Test rows come from tests/test-plan.md. "Record green" means marking each row green in tests/test-plan.md together with the exact command that passed.

## 1. Article listing newest first with optional paging (RULE-051)

- [ ] 1.1 Write tests for the RULE-051 scenarios (listing without paging, listing with offset and limit, only one paging parameter supplied) from the matching test-plan rows. Run them and verify they fail (red) because the behavior is not implemented yet.
- [ ] 1.2 Implement the listing ordered by creation time, newest first. Apply offset and limit only when both are supplied. Add no default or maximum page size. Return articlesCount computed from the returned page. Verify the "without paging parameters" and "only one paging parameter" tests pass (all articles, newest first, no paging).
- [ ] 1.3 Verify the "offset and limit" test passes: the page is taken from the newest-first result, and articlesCount equals the number of articles in the returned page, not the total.
- [ ] 1.4 Re-run the RULE-051 tests. Record each test-plan row green with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-article-discovery-and-presentation` and verify it reports no RULE-051 mismatches.

## 2. Article filters by tag, author and favoriter (RULE-055, RULE-051)

- [ ] 2.1 Write tests for the RULE-055 scenarios (filter by tag, filter by author, filter by favoriter, no match) from the matching test-plan rows. Include an exact-match case where a partial value returns nothing. Run them and verify they fail (red).
- [ ] 2.2 Implement the tag filter as an exact match on tag name. Name it by its behavior, not the legacy misspelling. Verify the "filter by tag" and "no match" tests pass.
- [ ] 2.3 Implement the author filter (exact author username) and the favoriter filter (exact username of a user who favorited the article). Wire all three filters into the listing. Verify the "filter by author" and "filter by favoriter" tests pass.
- [ ] 2.4 Verify the target database collation for the filter columns and note the result in the test-plan row for exact matching. Verify with a test that shows the observed case-sensitivity matches the recorded collation behavior.
- [ ] 2.5 Re-run the RULE-055 tests. Record each row green with the exact command that passed. Run the parity harness (`python .derive-spec/parity/harness.py openspec/changes/derive-article-discovery-and-presentation`) and verify it reports no RULE-055 mismatches.

## 3. Feed of followed users' articles (RULE-050)

- [ ] 3.1 Write tests for the RULE-050 scenarios (authenticated user requests feed, article by an unrelated author) from the matching test-plan rows. Build fixtures so the relationship is the one the spec calls the user's followers collection. Run the tests and verify they fail (red).
- [ ] 3.2 Implement the authenticated feed returning all articles whose author is in the current user's followers collection, with no paging. Verify the "authenticated user requests feed" test passes and returns every matching article with no page limit.
- [ ] 3.3 Verify the "unrelated author" test passes: articles by authors outside the followers collection are excluded.
- [ ] 3.4 Re-run the RULE-050 tests. Record each row green with the exact command that passed. Run the parity harness (`python .derive-spec/parity/harness.py openspec/changes/derive-article-discovery-and-presentation`) and verify it reports no RULE-050 mismatches.

## 4. Article representation with favorites and tags (RULE-002)

- [ ] 4.1 Write tests for the RULE-002 scenarios (viewer has favorited, viewer has not favorited, no viewing user, internal identifiers omitted) from the matching test-plan rows. Run them and verify they fail (red).
- [ ] 4.2 Implement the article representation without id and user_id, and with author (the article's user) and tagList (tag names). Verify the "internal identifiers omitted" test passes: no id or user_id key, and author and tagList are present.
- [ ] 4.3 Implement favorited (true only when the viewing user has favorited the article, false otherwise, including when there is no viewing user) and favoritesCount (the number of users who favorited the article). Verify the three favorited tests pass and favoritesCount matches the fixture count.
- [ ] 4.4 Re-run the RULE-002 tests. Record each row green with the exact command that passed. Run the parity harness (`python .derive-spec/parity/harness.py openspec/changes/derive-article-discovery-and-presentation`) and verify it reports no RULE-002 mismatches.

## 5. Tag listing (RULE-069)

- [ ] 5.1 Write tests for the RULE-069 scenarios (tags requested, unauthenticated request) from the matching test-plan rows. Run them and verify they fail (red).
- [ ] 5.2 Implement the tag listing returning an array of the names of all tags, with no filtering, paging or authentication. Verify both tests pass: every tag name is returned, and the same array is returned with no signed-in user.
- [ ] 5.3 Re-run the RULE-069 tests. Record each row green with the exact command that passed. Run the parity harness (`python .derive-spec/parity/harness.py openspec/changes/derive-article-discovery-and-presentation`) and verify it reports no RULE-069 mismatches.
