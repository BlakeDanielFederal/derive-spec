# Tasks

Open questions in design.md are gated inside the groups they affect. Each gate task must be settled by a person before that group's implementation tasks start. Until then, the legacy baseline in design.md applies.

## 1. Feed of followed users' articles (RULE-044)

- [ ] 1.1 Get a decision on the feed direction (design.md open question, spec-affecting). Ask whether the follow relationship should return the users the current user follows or the users who follow them. Record the answer in design.md. If it differs from the legacy baseline, update the RULE-044 requirement text and scenarios first. Verify that design.md shows the recorded decision and that the spec and test-plan rows match it.
- [ ] 1.2 Write tests from the tests/test-plan.md rows for RULE-044. Cover: an authenticated user gets the followed-author articles newest first, and offset and limit are ignored. Run them and verify they fail (red).
- [ ] 1.3 Implement the feed as an unpaged, newest-first collection based on the decided follow relationship, and verify with the "Authenticated user requests the feed" and "Paging parameters supplied to the feed" tests.
- [ ] 1.4 Re-run the RULE-044 tests. Record each test-plan row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-article-discovery` and verify it reports no RULE-044 mismatch.

## 2. Public article listing with filters and pagination (RULE-045)

- [ ] 2.1 Get decisions on three open questions: (a) whether listing requires authentication, (b) whether `articlesCount` is the paged count or the total before paging, and (c) whether the tag filter worked in legacy. Record them in design.md. If any answer changes behavior, update the RULE-045 spec text first. Verify that design.md records all three and the spec matches.
- [ ] 2.2 Write tests from the tests/test-plan.md rows for RULE-045. Cover: list without parameters, both offset and limit, only one paging parameter, supplied filters, newest-first order, no default limit, and the `{articles, articlesCount}` response shape. Run them and verify they fail (red).
- [ ] 2.3 Implement the listing as one newest-first relation with optional independent filters. Apply paging only when both offset and limit are present, and compute `articlesCount` as decided in 2.1. Verify with the "List without parameters", "Both offset and limit supplied" and "Only one paging parameter supplied" tests.
- [ ] 2.4 Implement the authentication behavior decided in 2.1 for the listing endpoint and verify with a test for the decided behavior (anonymous request allowed or rejected).
- [ ] 2.5 Re-run the RULE-045 tests. Record each row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-article-discovery` and verify it reports no RULE-045 mismatch.

## 3. Article filter matching (RULE-058)

- [ ] 3.1 Write tests from the tests/test-plan.md rows for RULE-058. Cover: exact tag name match, exact username match, favorited filter, and a partial value returning nothing. Run them and verify they fail (red).
- [ ] 3.2 Implement the tag, author and favorited filters as exact-match joins. Use a correctly spelled tag filter name (design D9). Verify with the "Filter by tag name", "Filter by author username" and "Partial value does not match" tests.
- [ ] 3.3 Re-run the RULE-058 tests. Record each row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-article-discovery` and verify it reports no RULE-058 mismatch.

## 4. Slug-keyed articles with nested comments and feed (RULE-051)

- [ ] 4.1 Write tests from the tests/test-plan.md rows for RULE-051. Cover: comment list, create and delete under an article slug, no comment update or single show, and the feed address not being treated as slug "feed". Run them and verify they fail (red).
- [ ] 4.2 Implement slug-keyed article addressing and nested comment routes limited to list, create and delete under the versioned API. Verify with the "Comment operations under an article slug" and "Comment update or single show" tests.
- [ ] 4.3 Declare the feed as a collection route that matches before the slug route, and verify with the "Feed address is not treated as a slug" test.
- [ ] 4.4 Re-run the RULE-051 tests. Record each row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-article-discovery` and verify it reports no RULE-051 mismatch.

## 5. Root-level resource routes for comments, tags and articles (RULE-052)

- [ ] 5.1 Get a decision on whether the root-level comments, tags and articles routes are intentional or scaffold leftovers (design D8, open question). Record it in design.md. If they are leftovers, update the RULE-052 spec text and test-plan rows to remove the requirement before continuing. Verify that design.md records the decision and the spec matches it.
- [ ] 5.2 If the routes are kept, write tests from the tests/test-plan.md rows for RULE-052. Cover: a standard REST request at a root-level path dispatches to the matching action, and a root-level article is addressed by id. Run them and verify they fail (red).
- [ ] 5.3 If the routes are kept, implement the unrestricted root-level routes for comments, tags and articles, with articles keyed by id. Verify with the "Standard REST request at a root-level path" and "Root-level article addressed by id" tests. If they are removed, verify instead that the spec and test plan no longer contain the requirement.
- [ ] 5.4 Re-run the RULE-052 tests, or the removal check. Record each row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-article-discovery` and verify it reports no RULE-052 mismatch.

## 6. Tag listing (RULE-060)

- [ ] 6.1 Write tests from the tests/test-plan.md rows for RULE-060. Cover: GET /api/tags returns the tag list, and create, update and delete under /api/tags are not provided. Run them and verify they fail (red).
- [ ] 6.2 Implement the tag list as the only tag operation under the versioned API. Verify with the "Client lists tags" and "Other tag operations under the versioned API" tests.
- [ ] 6.3 Re-run the RULE-060 tests. Record each row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-article-discovery` and verify it reports no RULE-060 mismatch.
