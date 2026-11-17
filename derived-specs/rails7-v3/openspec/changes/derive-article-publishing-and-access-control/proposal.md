# Proposal

## Why

The legacy system has no written contract for how articles are listed, looked up, changed and removed, or for who may change or remove them. The behavior exists only in code, and several details are ambiguous: how unknown or duplicate article identifiers are handled, and what happens to related content when an article is deleted. Capturing these rules as a verified spec gives the rebuilt system a baseline to preserve or deliberately change.

## What Changes

- Document article listing: newest first, with filtering by tag, author and favorited. Paging applies only when both offset and limit are supplied (RULE-033).
- Document article lookup by its public slug identifier. The first matching article is used (RULE-034).
- Document owner-only update: a non-owner is refused as unauthorized (RULE-032).
- Document owner-only delete: a non-owner is refused as unauthorized (RULE-027).
- Document the shared ownership check. A user owns a resource only when the resource's recorded user matches the current user (RULE-030).
- Document the article data constraints. Title, slug and body are not required, and slugs are not guaranteed unique at the storage level (RULE-011).
- Document that full create, read, update and delete routes for articles are exposed at the top level without restriction, alongside the equivalent routes for tags and comments (RULE-040).
- No behavior is changed by this proposal. It records the legacy contract.
- Suspected defects and open questions go to design.md and are not written as requirements:
  - Unknown slugs produce a server error rather than a not-found response (RULE-034, RULE-032).
  - Slug uniqueness and presence are not enforced (RULE-011).
  - Comments have no defined fate when their article is deleted (RULE-027).
  - The article count in listings is computed after paging (RULE-033).
  - Tag-list input on update may cause an error (RULE-032).
  - It is unclear whether the unscoped top-level routes are intentional (RULE-040).

## Capabilities

### New Capabilities
- `content/articles`: Article lifecycle covering listing with filters and ordering, slug-based lookup, owner-only update and delete, the ownership check, article data constraints, and article route exposure (RULE-011, RULE-027, RULE-030, RULE-032, RULE-033, RULE-034, RULE-040).

### Modified Capabilities
None. No existing specs are changed.

## Impact

- **Specs:** adds `specs/content/articles/spec.md`.
- **Legacy sources cited:**
  - article controller (listing, lookup, update, delete)
  - shared controller ownership check
  - database schema for articles
  - route definitions
- **Out of scope:**
  - authentication and session handling
  - comment, tag and favorite behavior beyond their interaction with article deletion and listing filters
  - serialization and response formatting
  - infrastructure, deployment and UI
  - fixing the suspected defects, which design.md tracks as open questions for the rebuild
- **Dependencies:** none introduced.
