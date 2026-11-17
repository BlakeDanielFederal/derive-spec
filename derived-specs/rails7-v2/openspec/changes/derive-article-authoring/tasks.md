# Tasks

Open Questions in design.md (slug freezing, 404 for unknown slug, tag re-sync on update, uniqueness on update, cascade on delete, 401 vs 403, RULE-021 priority) are not decided by these tasks. Each task implements only the legacy behavior in the spec. Behavior the spec leaves open is not asserted by any test.

## 1. Slug derived from title (RULE-001)

- [ ] 1.1 Write tests for the "Slug on create" and "Slug on update" scenarios from the RULE-001 rows in `tests/test-plan.md`. Run them and verify they fail (red).
- [ ] 1.2 Implement slug derivation (lowercase title, runs of non-alphanumerics replaced by hyphens), recomputed on every save. Verify with a test that creating "How to Train Your Dragon" yields "how-to-train-your-dragon", and a test that saving a changed title recomputes the slug.
- [ ] 1.3 Re-run the RULE-001 tests, record each row `green` in `tests/test-plan.md` with the exact command that passed, then run `python .derive-spec/parity/harness.py openspec/changes/derive-article-authoring` and verify it reports no RULE-001 mismatch.

## 2. Article lookup by slug (RULE-057)

- [ ] 2.1 Write tests for the "Existing slug" and "Unmatched slug" scenarios from the RULE-057 rows in `tests/test-plan.md`. Run them and verify they fail (red). The unmatched-slug test asserts only that no article is found, not a 404 or 500.
- [ ] 2.2 Implement single-article lookup by the request's slug. Verify that an existing slug resolves to that article and an unmatched slug resolves to no article.
- [ ] 2.3 Re-run the RULE-057 tests, record each row `green` with the exact command that passed, then run `python .derive-spec/parity/harness.py openspec/changes/derive-article-authoring` and verify it reports no RULE-057 mismatch.

## 3. Slug is not required to be unique in storage (RULE-056)

- [ ] 3.1 Write a test for the "Two articles with the same slug" scenario from the RULE-056 rows in `tests/test-plan.md`. Run it and verify it fails (red).
- [ ] 3.2 Implement article storage with a non-unique lookup index on slug and no uniqueness constraint. Verify that two articles with the same slug are both persisted.
- [ ] 3.3 Re-run the RULE-056 test, record the row `green` with the exact command that passed, then run `python .derive-spec/parity/harness.py openspec/changes/derive-article-authoring` and verify it reports no RULE-056 mismatch.

## 4. Article required fields (RULE-013)

- [ ] 4.1 Write tests for the "Blank title" and "Blank description or body" scenarios from the RULE-013 rows in `tests/test-plan.md`. Run them and verify they fail (red).
- [ ] 4.2 Implement the presence validation for title, description and body. Verify that saving with any one blank is rejected, the record is not persisted, and the errors name the blank field.
- [ ] 4.3 Re-run the RULE-013 tests, record each row `green` with the exact command that passed, then run `python .derive-spec/parity/harness.py openspec/changes/derive-article-authoring` and verify it reports no RULE-013 mismatch.

## 5. Article title unique on creation (RULE-014)

- [ ] 5.1 Write tests for the "Duplicate title on create" and "Distinct title on create" scenarios from the RULE-014 rows in `tests/test-plan.md`. Run them and verify they fail (red). Do not add a test that asserts uniqueness on update.
- [ ] 5.2 Implement the title uniqueness validation, applied on create only. Verify that a duplicate title is rejected on create and a distinct title passes.
- [ ] 5.3 Re-run the RULE-014 tests, record each row `green` with the exact command that passed, then run `python .derive-spec/parity/harness.py openspec/changes/derive-article-authoring` and verify it reports no RULE-014 mismatch.

## 6. Create article with tags (RULE-021)

- [ ] 6.1 Write tests for the "Successful creation" and "Failed validation on creation" scenarios from the RULE-021 rows in `tests/test-plan.md`. Run them and verify they fail (red).
- [ ] 6.2 Implement article creation for an authenticated user. It permits title, description, body and a tag list, builds the article under the current user, syncs tags only after a successful save, and returns 422 with the errors on failure. Verify that a valid payload persists the article with the current user as owner and returns it. Verify that an invalid payload returns 422 with the errors and creates no tags.
- [ ] 6.3 Re-run the RULE-021 tests, record each row `green` with the exact command that passed, then run `python .derive-spec/parity/harness.py openspec/changes/derive-article-authoring` and verify it reports no RULE-021 mismatch.

## 7. Tag sync by find-or-create (RULE-028)

- [ ] 7.1 Write tests for the "Existing tag" and "New tag" scenarios from the RULE-028 rows in `tests/test-plan.md`. Run them and verify they fail (red). Do not assert removal or de-duplication behavior.
- [ ] 7.2 Implement tag sync that finds or creates each tag by name and attaches it to the article. Verify that an existing tag is attached without being recreated, and that an unknown name creates a tag and attaches it.
- [ ] 7.3 Re-run the RULE-028 tests, record each row `green` with the exact command that passed, then run `python .derive-spec/parity/harness.py openspec/changes/derive-article-authoring` and verify it reports no RULE-028 mismatch.

## 8. Ownership check (RULE-012)

- [ ] 8.1 Write tests for the "Matching user" and "Different user" scenarios from the RULE-012 rows in `tests/test-plan.md`. Run them and verify they fail (red).
- [ ] 8.2 Implement a single shared ownership check that is true only when the record's user id equals the current user's id. Verify that a matching id returns true and a different id returns false.
- [ ] 8.3 Re-run the RULE-012 tests, record each row `green` with the exact command that passed, then run `python .derive-spec/parity/harness.py openspec/changes/derive-article-authoring` and verify it reports no RULE-012 mismatch.

## 9. Only author may update article (RULE-004)

- [ ] 9.1 Write tests for the "Non-owner update", "Owner valid update" and "Owner invalid update" scenarios from the RULE-004 rows in `tests/test-plan.md`. Run them and verify they fail (red). Do not assert behavior for an unknown slug or for tag re-sync on update.
- [ ] 9.2 Implement article update using the shared ownership check from group 8 before any change. A non-owner gets 401 and the article is unchanged. A valid owner update is saved and the article returned. A failed validation returns 422 with the errors. Verify with the three scenario tests.
- [ ] 9.3 Re-run the RULE-004 tests, record each row `green` with the exact command that passed, then run `python .derive-spec/parity/harness.py openspec/changes/derive-article-authoring` and verify it reports no RULE-004 mismatch.

## 10. Only author may delete article (RULE-019)

- [ ] 10.1 Write tests for the "Non-owner delete" and "Owner delete" scenarios from the RULE-019 rows in `tests/test-plan.md`. Run them and verify they fail (red). Do not assert behavior for an unknown slug or for comments and favorites of the deleted article.
- [ ] 10.2 Implement article deletion using the shared ownership check from group 8. A non-owner gets 401 and the article remains. An owner's article is destroyed. Verify with the two scenario tests.
- [ ] 10.3 Re-run the RULE-019 tests, record each row `green` with the exact command that passed, then run `python .derive-spec/parity/harness.py openspec/changes/derive-article-authoring` and verify it reports no RULE-019 mismatch.

## 11. Integration check

- [ ] 11.1 Run the full article-authoring suite and `python .derive-spec/parity/harness.py openspec/changes/derive-article-authoring`. Verify that every row in `tests/test-plan.md` is `green` and the harness reports no mismatches across RULE-001, 004, 012, 013, 014, 019, 021, 028, 056 and 057.

## Workflow follow-up

- Resolve the design.md Open Questions with an SME before any task changes the legacy behavior recorded here.
- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
