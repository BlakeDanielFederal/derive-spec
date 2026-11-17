# Proposal

## Why

The legacy system lets people create, edit, delete and look up articles, with only the author allowed to change or remove their own work. This behavior is spread across several places and has no written contract. Some of it is defective or ambiguous: tags are not handled on edit, slugs can collide, and an unknown slug causes a server error. The rebuilt system needs one clear specification of article authoring and ownership so those behaviors are preserved on purpose, and the open defects are decided deliberately.

## What Changes

- Introduce a capability that covers the article lifecycle: create, edit, delete and look up by slug.
- **Creation (RULE-025):** a new article is created from a title, description, body and a list of tags. Tags are synchronized and the saved article is returned.
- **Tag synchronization (RULE-030):** each tag name is found or created, then attached to the article. The legacy behavior only adds tags and never removes them. Duplicate attachment is possible. Both points are recorded as open questions, not as requirements.
- **Slug (RULE-001):** a URL-safe, lowercase, hyphen-separated slug is derived from the title on every save. A rename therefore changes the slug and breaks old links. A symbols-only title can produce an empty slug.
- **Slug lookup (RULE-013, RULE-067):** articles are located by slug. The legacy system does not enforce slug uniqueness, so duplicates are possible. An unknown slug produces a server error rather than a not-found response. Both are flagged as defects to resolve.
- **Author-only edit (RULE-005):** only the article's owner may edit it. Others receive an unauthorized response. Whether the response should be 403 instead of 401, and whether edit should change tags, are open questions.
- **Author-only delete (RULE-023):** only the owner may delete an article. Deletion is permanent, and there is no draft, published or soft-delete state (RULE-043).
- **Ownership check (RULE-049):** an article belongs to a user if its user reference equals the current user.
- **Timestamps (RULE-044):** created and updated times are always recorded on articles.
- Suspected defects and SME questions go into design.md. They do not go into requirement text.

## Capabilities

### New Capabilities
- `content/article-authoring`: creating, editing, deleting and looking up articles by slug. Covers author-only authorization, slug derivation from the title, tag synchronization, hard deletion and record timestamps (RULE-001, RULE-005, RULE-013, RULE-023, RULE-025, RULE-030, RULE-043, RULE-044, RULE-049, RULE-067).

### Modified Capabilities

None. No specs exist yet under `openspec/specs/`.

## Impact

- **Behavior in scope:** article create, update, delete and show-by-slug. Also the slug and tag rules and the author-only ownership check these operations use.
- **Data in scope:** the article's title, slug, description, body, owner and timestamps. Also its tag associations.
- **Out of scope:**
  - Authentication and session handling, beyond identifying the current user.
  - Comments and favorites, including cleanup of them when an article is deleted.
  - Article feeds, listing and filtering.
  - Request routing, serialization format and other plumbing.
  - Database infrastructure and index mechanics, beyond the observable slug and uniqueness behavior.
  - UI.
- **Open questions for design.md:**
  - Slug stability on rename.
  - Slug uniqueness and handling of empty slugs.
  - Not-found response for unknown slugs.
  - Tag replacement versus append on edit, and duplicate tag attachments.
  - 401 versus 403 for non-owners.
  - Priority of the slug rule (RULE-001), which needs SME confirmation.
