# Tasks

Each group follows the same order: write the tests for the key's scenarios (rows in `tests/test-plan.md`) and see them fail, implement, then re-run, record each row `green` with the exact passing command, and run the parity harness: `python .derive-spec/parity/harness.py openspec/changes/derive-article-authoring-and-ownership`.

Notes:
- Groups 6 and 7 use the shared owner check from group 8 (RULE-049). Do group 8 before them.
- The open questions in design.md (slug stability, tags on edit, 401 vs 403, 404 for unknown slug, tag replacement and duplicates, slug uniqueness) are unresolved. Tasks do not implement or assert any of them. Tests must not assert behavior the specs leave open.

## 1. Slug derived from title on every save (RULE-001)

- [ ] 1.1 Write tests from the test-plan rows for the scenarios "Slug set on create" (title "Hello World Again" gives "hello-world-again") and "Slug recomputed on update" (title changed to "New Title" gives "new-title"). Run them and verify both fail (red).
- [ ] 1.2 Implement slug derivation from the title on every save (create and update). The slug must be lowercase, URL-safe and hyphen-separated. Verify with the two slug tests from 1.1.
- [ ] 1.3 Re-run the slug tests and verify they pass. Record each test-plan row `green` with the exact command that passed. Run the parity harness for this change and verify it reports no mismatch for RULE-001.

## 2. Article creation with tag sync (RULE-025)

- [ ] 2.1 Write tests from the test-plan rows for "Successful creation" (title, description, body and tag list are submitted, tags are synchronized, the saved article is returned) and "Missing article payload" (the request is rejected as a missing parameter and no article is created). Run them and verify both fail (red).
- [ ] 2.2 Implement article creation. On a successful save it synchronizes tags and returns the saved article. A request without the article key is rejected as a missing parameter. Verify with the two creation tests from 2.1.
- [ ] 2.3 Re-run the creation tests and verify they pass. Record each row `green` with the exact command that passed. Run the parity harness and verify it reports no mismatch for RULE-025.

## 3. Tag sync by name with find-or-create (RULE-030)

- [ ] 3.1 Write tests from the test-plan rows for "Existing tag attached" (a name matching an existing tag attaches that tag) and "New tag created" (an unmatched name creates a tag with that name and attaches it). Run them and verify both fail (red).
- [ ] 3.2 Implement tag sync: for each name, find or create the tag and attach it to the article. Do not add replacement or de-duplication, because those are open questions. Verify with the two tag tests from 3.1.
- [ ] 3.3 Re-run the tag tests and verify they pass. Record each row `green` with the exact command that passed. Run the parity harness and verify it reports no mismatch for RULE-030.

## 4. Article lookup by slug (RULE-013)

- [ ] 4.1 Write tests from the test-plan rows for "Slug matches an article" (that article is used for the request) and "No article matches" (the request fails and no article is returned). Do not assert a specific status code for the failure. Run them and verify they fail (red).
- [ ] 4.2 Implement lookup of the article by slug for edit and delete requests, and make the request fail without returning an article when nothing matches. Verify with the two lookup tests from 4.1.
- [ ] 4.3 Re-run the lookup tests and verify they pass. Record each row `green` with the exact command that passed. Run the parity harness and verify it reports no mismatch for RULE-013.

## 5. Slug is not required to be unique (RULE-067)

- [ ] 5.1 Write a test from the test-plan row for "Two articles share a slug" (both articles are stored). The test also covers an article saved with empty title, slug, description and body at the storage level. Run it and verify it fails (red).
- [ ] 5.2 Implement the storage so slug has a non-unique index and the four text fields are nullable. Do not add uniqueness or presence validation. Verify with the test from 5.1 and by inspecting the schema for a non-unique slug index.
- [ ] 5.3 Re-run the test and verify it passes. Record the row `green` with the exact command that passed. Run the parity harness and verify it reports no mismatch for RULE-067.

## 6. Only the author may edit an article (RULE-005)

- [ ] 6.1 Write a test from the test-plan row for "Non-owner edit rejected" (a non-owner edit gets 401 Unauthorized and the article is unchanged). Run it and verify it fails (red).
- [ ] 6.2 Implement the edit authorization using the shared owner check, so a non-owner gets 401 Unauthorized and the article is not modified. Do not specify tag changes on edit. Verify with the test from 6.1.
- [ ] 6.3 Re-run the test and verify it passes. Record the row `green` with the exact command that passed. Run the parity harness and verify it reports no mismatch for RULE-005.

## 7. Only the author may delete an article (RULE-023)

- [ ] 7.1 Write a test from the test-plan row for "Owner deletes" (the article is destroyed and no longer exists). Run it and verify it fails (red).
- [ ] 7.2 Implement deletion as a permanent destroy, allowed only when the shared owner check passes. Verify with the test from 7.1 by confirming the article can no longer be found.
- [ ] 7.3 Re-run the test and verify it passes. Record the row `green` with the exact command that passed. Run the parity harness and verify it reports no mismatch for RULE-023.

## 8. Owner check (RULE-049)

- [ ] 8.1 Write tests from the test-plan rows for "Matching user" (the check is true) and "Different user" (the check is false). Run them and verify both fail (red).
- [ ] 8.2 Implement one shared owner check that is true only when the record's user reference equals the current user's id. Groups 6 and 7 must reuse it. Verify with the two tests from 8.1.
- [ ] 8.3 Re-run the tests and verify they pass. Record each row `green` with the exact command that passed. Run the parity harness and verify it reports no mismatch for RULE-049.

## 9. No state or status fields on articles (RULE-043)

- [ ] 9.1 Write a test from the test-plan row for "Deletion is permanent" (after delete, no record remains marked as deleted or draft). The test also checks that the article schema has no published, draft or soft-delete field. Run it and verify it fails (red).
- [ ] 9.2 Implement the article storage without any state, status or soft-delete field, with deletion removing the row. Verify with the test from 9.1.
- [ ] 9.3 Re-run the test and verify it passes. Record the row `green` with the exact command that passed. Run the parity harness and verify it reports no mismatch for RULE-043.

## 10. Record timestamps (RULE-044)

- [ ] 10.1 Write tests from the test-plan rows for "Timestamps on create" (created and updated times are set) and "Updated time on update" (updated time is present). Run them and verify both fail (red).
- [ ] 10.2 Implement NOT NULL created and updated times on articles, set on create and update. Verify with the two tests from 10.1 and by inspecting the schema for NOT NULL on both columns.
- [ ] 10.3 Re-run the tests and verify they pass. Record each row `green` with the exact command that passed. Run the parity harness and verify it reports no mismatch for RULE-044.

## Workflow follow-up

- Resolve the design.md open questions with an SME before extending behavior beyond these specs.
- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
