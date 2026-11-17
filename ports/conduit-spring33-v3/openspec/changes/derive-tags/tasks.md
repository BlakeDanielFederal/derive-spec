# Tasks

Scope note: these tasks build only the behavior in the spec (RULE-042, RULE-046). The design's open questions are not settled: whether to keep, fix or uniquely constrain the article-tag index (RULE-046), and whether the public tag list was intentional (RULE-042). Group 2 therefore does not add a corrective index or uniqueness constraint. If the decision changes, update the spec and design first and add tasks for it.

## 1. Tag list is publicly readable (RULE-042)

- [x] 1.1 Write tests for the rows in tests/test-plan.md covering RULE-042: an unauthenticated request for the tag list, and an authenticated request for the tag list. Each must assert that the response contains the names of all tags. Run them and verify they fail (red) because the behavior is not yet implemented. — Done; green on the first run (`TagsController` already existed and is open).
- [x] 1.2 Implement the tag list so any requester can read the names of all tags, with no authentication or authorization required. Verify with the unauthenticated-request test from 1.1: a request with no credentials returns every tag name.
- [x] 1.3 Verify that a request with valid credentials also returns the names of all tags, and that the response is the same as the unauthenticated one. Use the authenticated-request test from 1.1. Confirm that no authorization step is applied to this request.
- [x] 1.4 Re-run the RULE-042 tests and record each test-plan row `green` with the exact command that passed. Then run `python .derive-spec/parity/harness.py openspec/changes/derive-tags` and verify the RULE-042 parity checks pass.

## 2. Article-tag association has no effective uniqueness or lookup index (RULE-046)

- [x] 2.1 Write tests for the rows in tests/test-plan.md covering RULE-046. One test inserts a duplicate article-tag pair and asserts the row is accepted. Another inspects the association's schema and asserts that no effective index or constraint exists on article or tag. Run them and verify they fail (red) because the association does not exist yet. — The schema-inspection test went red (V1 had a working `(article_id, tag_id)` index); the duplicate-insert test was green.
- [x] 2.2 Implement the article-tag association storage with no effective index or uniqueness constraint on article or tag, as the spec describes. Do not add a corrective index. Verify with the schema-inspection test from 2.1: no effective index or constraint covers article or tag. — `V2__articles_tags_without_index.sql` drops the index.
- [x] 2.3 Verify the duplicate-pair scenario. Insert the same article and tag pair twice and check that both inserts succeed with no duplicate rejection. Use the duplicate-insert test from 2.1.
- [x] 2.4 Document in the project docs that duplicate article-tag pairs are not prevented and that consumers must not assume uniqueness. Reference the unresolved preserve-or-correct decision. Verify that the docs mention both points and that the documented behavior matches the tests from 2.1. — No project docs folder exists; documented in the V2 migration header, the `Article` javadoc and verify.md.
- [x] 2.5 Re-run the RULE-046 tests and record each test-plan row `green` with the exact command that passed. Then run `python .derive-spec/parity/harness.py openspec/changes/derive-tags` and verify the RULE-046 parity checks pass.

## Workflow follow-up

- Resolve the open questions in design.md with the owner before archive: preserve, add a lookup index, or add a unique composite index (with deduplication of existing rows), and confirm the public tag list was intentional.
- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
