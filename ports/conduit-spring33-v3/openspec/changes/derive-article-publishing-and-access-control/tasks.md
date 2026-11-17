# Tasks

Scope note: these tasks implement the behavior in the spec delta exactly as observed. The suspected defects and Open Questions in design.md (unknown slug returning 500, `tagList` on update, `articlesCount` after paging, comment handling on delete, null/duplicate slugs, unrestricted routes) are not resolved here. No task builds a fix or a specific choice for them. If a human decision on any of them changes what gets built, record it in design.md and update the affected group before starting that group.

Parity command for every group: `python .derive-spec/parity/harness.py openspec/changes/derive-article-publishing-and-access-control`

## 1. Article listing, newest first, with filters (RULE-033)

- [ ] 1.1 Write tests for the RULE-033 rows in `tests/test-plan.md`: default newest-first ordering, tag/author/favorited filters, offset+limit paging, and offset-only or limit-only being ignored. Run them and verify they fail (red) before any implementation.
- [ ] 1.2 Implement the article listing with creation-time-descending order, the three optional filters, and paging applied only when both offset and limit are present. Verify the scenarios "Default ordering", "Filter by tag, author or favorited" and "Both offset and limit supplied" pass.
- [ ] 1.3 Verify that a request with only offset or only limit applies no paging. Re-run the group's tests, record each RULE-033 row `green` in `tests/test-plan.md` with the exact passing command, and run the parity harness, which must report no RULE-033 mismatch.

## 2. Article lookup by slug (RULE-034)

- [ ] 2.1 Write tests for the RULE-034 rows in `tests/test-plan.md`: a slug that matches one article, and a slug shared by several articles, where the first match is used. Run them and verify they fail (red).
- [ ] 2.2 Implement slug-based lookup for slug-addressed actions, loading the first article with the requested slug. Verify the scenarios "Slug matches an article" and "Several articles share a slug" pass.
- [ ] 2.3 Re-run the group's tests, record each RULE-034 row `green` with the exact passing command, and run the parity harness, which must report no RULE-034 mismatch. The unknown-slug outcome stays unspecified pending the design.md Open Question.

## 3. Ownership check (RULE-030)

- [ ] 3.1 Write tests for the RULE-030 rows in `tests/test-plan.md`: matching user identifier gives true, differing identifier gives false. Run them and verify they fail (red).
- [ ] 3.2 Implement one shared ownership predicate that is true only when the resource's user identifier equals the current user's identifier. Verify the scenarios "Matching user" and "Different user" pass.
- [ ] 3.3 Re-run the group's tests, record each RULE-030 row `green` with the exact passing command, and run the parity harness, which must report no RULE-030 mismatch.

## 4. Only the owner can update an article (RULE-032)

- [ ] 4.1 Write tests for the RULE-032 rows in `tests/test-plan.md`: a non-owner update gets an unauthorized response and leaves the article unchanged, and an owner update is applied. Run them and verify they fail (red).
- [ ] 4.2 Implement the update action so it uses the shared ownership predicate from group 3 and refuses non-owners with an unauthorized response. Verify the scenarios "Non-owner updates" and "Owner updates" pass.
- [ ] 4.3 Re-run the group's tests, record each RULE-032 row `green` with the exact passing command, and run the parity harness, which must report no RULE-032 mismatch. The `tagList` handling and unknown-slug behavior stay unspecified pending the design.md Open Question.

## 5. Only the owner can delete an article (RULE-027)

- [ ] 5.1 Write tests for the RULE-027 rows in `tests/test-plan.md`: a non-owner delete gets an unauthorized response and the article remains, and an owner delete removes the article and its tag and favorite join records. Run them and verify they fail (red).
- [ ] 5.2 Implement the delete action so it uses the shared ownership predicate and refuses non-owners with an unauthorized response. Make sure deleting removes the tag and favorite join records. Verify the scenarios "Non-owner deletes" and "Owner deletes" pass.
- [ ] 5.3 Re-run the group's tests, record each RULE-027 row `green` with the exact passing command, and run the parity harness, which must report no RULE-027 mismatch. The outcome for comments on delete stays unspecified pending the design.md Open Question.

## 6. Article fields are not required at the storage level (RULE-011)

- [ ] 6.1 Write tests for the RULE-011 rows in `tests/test-plan.md`: saving an article with a null title or slug, and saving an article with a duplicate slug, must both be accepted at the storage level. Run them and verify they fail (red).
- [ ] 6.2 Define the article storage with no NOT NULL constraint on title, slug or body and a non-unique slug index. Verify the scenarios "Missing title or slug" and "Duplicate slug" pass.
- [ ] 6.3 Re-run the group's tests, record each RULE-011 row `green` with the exact passing command, and run the parity harness, which must report no RULE-011 mismatch. Whether the model layer validates presence or uniqueness stays unspecified pending the design.md Open Question.

## 7. Unrestricted top-level resource routes (RULE-040)

- [ ] 7.1 Write tests for the RULE-040 rows in `tests/test-plan.md`: routing tests for the full create/read/update/delete set at the top-level articles, comments and tags paths. Run them and verify they fail (red).
- [ ] 7.2 Add the unrestricted top-level routes for articles, comments and tags, with no action restriction. Verify the scenarios "Top-level article path" and "Top-level comments and tags paths" pass, including update and delete for comments and tags.
- [ ] 7.3 Re-run the group's tests, record each RULE-040 row `green` with the exact passing command, and run the parity harness, which must report no RULE-040 mismatch. Whether to keep these routes stays unspecified pending the design.md Open Question.

## Workflow follow-up

- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
