# Proposal

## Why

The rebuilt Conduit service needs a foundation: the core data model, its persistence constraints, identity and uniqueness guards, secure password storage, and the demo data every later feature depends on. Favoriting, following, feeds and article authoring all assume these records and guarantees exist, so they must be specified first and match the legacy behavior.

## What Changes

- **Users**: username, email and password are required, and email and username must be unique on creation (RULE-006). The data store also enforces unique username and email, and image and bio are optional (RULE-014).
- **Passwords**: only a digest of the password is ever stored (RULE-029).
- **Articles**: title, description and body are required on create and update (RULE-009). Titles must be unique on creation (RULE-010). An article is owned by the authenticated user who created it (RULE-015). Its slug is derived from the title when it is saved (RULE-002).
- **Tags**: tag names are unique (RULE-012). Tags named on an article are found or created and attached to it (RULE-017).
- **Comments**: a comment must reference an existing article and user, and the data store enforces this. Creation and modification times are recorded automatically (RULE-013, RULE-025).
- **Relationship records**: favorites (RULE-023) and follows (RULE-024) are stored as plain pair records. The legacy data store does not enforce uniqueness, non-null ids or referential integrity on them (RULE-013, RULE-023, RULE-024). Only the stored records are in scope here, not favoriting or following behavior.
- **Shared model base**: all persisted models share one common base (RULE-044).
- **Seed data**: three demo users (John, Steve and Jenna) can be loaded with a shared development password (RULE-026). Seeding is limited to non-production use.
- Suspected legacy defects (update paths skipping uniqueness checks, slug collisions, missing tagList handling, non-unique pair records) are open questions for design.md. They are not requirements.

### Out of scope

- Favoriting, following, feeds and profile behavior.
- Serialization and response shapes.
- Routes and authorization policies.
- Authentication token handling.
- Infrastructure and plumbing: server, environment, mailer, storage, jobs and logging.

## Capabilities

### New Capabilities
- `platform/foundation`: core records and persistence constraints for users, articles, comments, tags, favorites and follows. It covers identity and uniqueness guards, digest-only password storage, the shared model base, article ownership, slug derivation, tag find-or-create, and demo seed data (RULE-002, RULE-006, RULE-009, RULE-010, RULE-012, RULE-013, RULE-014, RULE-015, RULE-017, RULE-023, RULE-024, RULE-025, RULE-026, RULE-029, RULE-044).

### Modified Capabilities

None.

## Impact

- New persisted data model: users, articles, comments, tags, and the favorite, follow and article-tag relationships. Stored rows must match the legacy table and column names.
- Validation failures surface to API clients as 422 responses. Data-store constraint violations on update paths are an open question in design.md.
- Later changes (authentication, articles, profiles, favorites, comments) depend on this capability.
- Demo seed data applies only to development and test environments.
