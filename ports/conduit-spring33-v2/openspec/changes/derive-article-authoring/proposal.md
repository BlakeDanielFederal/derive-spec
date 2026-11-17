# Proposal

## Why

The legacy system lets users create, update and delete articles, with ownership restrictions, URL slugs and tags. These behaviors are not yet captured as a behavior contract. The rebuilt system needs one so that the author-only rules and the identifier and tag semantics are preserved on purpose, not by accident.

## What Changes

- Define article creation for an authenticated user. The article is owned by its creator. Title, description and body are required (RULE-013, RULE-021). A failed validation returns a 422 response with the errors (RULE-021).
- Require a new article's title to be unique at creation. The legacy system does not recheck uniqueness on update (RULE-014).
- Derive a slug from the title each time the article is saved (RULE-001). Articles are looked up by slug (RULE-057). The legacy store does not enforce slug uniqueness (RULE-056).
- Sync tags on create by finding or creating each tag by name and attaching it to the article (RULE-028, RULE-021).
- Restrict updates to the article's author. A non-author gets 401. A valid update by the author is saved and returned. A failed validation returns 422 (RULE-004).
- Restrict deletion to the article's author. A non-author gets 401 (RULE-019).
- Define the ownership check used by both restrictions: the article's owner id must equal the current user's id (RULE-012).
- Record legacy defects and open questions in design.md, not as requirements. They are:
  - Renaming an article changes its slug and breaks existing links (RULE-001).
  - An unknown slug leads to a server error instead of a 404 (RULE-004, RULE-019, RULE-057).
  - Tags are only appended and never removed or de-duplicated (RULE-028).
  - Uniqueness is not enforced on update (RULE-014, RULE-056).
  - It is unclear whether updating the tag list re-syncs tags (RULE-004).
  - It is unclear what happens to comments and favorites when an article is deleted (RULE-019).
- Out of scope:
  - Authentication and session handling.
  - Article listing, feed and favoriting.
  - Comments.
  - Profile and user management.
  - Response serialization and UI.
  - Database and infrastructure plumbing.

No **BREAKING** changes: this is a derivation of existing behavior into a new spec.

## Capabilities

### New Capabilities
- `content/article-authoring`: Article creation, validation, author-only update and delete, slug derivation and lookup, and tag syncing (RULE-001, RULE-004, RULE-012, RULE-013, RULE-014, RULE-019, RULE-021, RULE-028, RULE-056, RULE-057).

### Modified Capabilities

None.

## Impact

- Adds the delta spec `specs/content/article-authoring/spec.md`.
- Legacy sources the rules were derived from: the article model, the articles controller, the shared ownership check in the application controller, and the articles table migration.
- Affects the article create, update, delete and single-article lookup endpoints of the rebuilt system.
- No new external dependencies.
- Open questions for SMEs go to design.md. They cover the 404 for unknown slugs, slug and title uniqueness on update, tag replacement on update, and cascade behavior on delete.
