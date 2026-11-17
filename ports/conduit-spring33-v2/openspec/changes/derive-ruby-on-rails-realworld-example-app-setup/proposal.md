# Proposal

## Why

The rebuilt Conduit service needs a persistent data foundation before any feature (auth, articles, favorites, follows, feeds) can be built on it. The legacy system defines this foundation through its core tables, their integrity constraints and its demo seed data. These must be captured as explicit behavior contracts so the new system stores rows that compare 1:1 with legacy.

## What Changes

- Define the persistent records for users, articles, comments and tags, and the association records for follows, article-tag links and article-user links (favorites). (RULE-036, RULE-037, RULE-038)
- Users: username, email and password are required when a user is saved, and the password is kept only as a one-way digest. Username and email must each be unique. Image and bio are optional, and the bio has no length limit. (RULE-007, RULE-008, RULE-009, RULE-043, RULE-061)
- Articles must have an existing author, and comments must have both an existing article and an existing author. Referenced rows cannot be removed while still referenced, because there is no cascade. (RULE-010, RULE-011, RULE-018)
- Tag names are unique. (RULE-017)
- Records in the main tables carry non-null creation and update timestamps. The follow and association tables carry none. (RULE-040)
- Demo seed data creates three sample users. It is limited to non-production use. (RULE-041)
- Legacy gaps are recorded as open questions in design.md, not as requirements. They include: no email format or password length check; case sensitivity of uniqueness; nullable username, email, digest and comment body; no uniqueness or foreign keys on the follow and association tables; a malformed article-tag index declaration; and the shared seed password. The specs capture the observable contract only.
- No **BREAKING** changes. This is a new system.

### Out of scope

- Authentication flow, token handling and profile updates.
- Favorite, follow and feed behavior, and routes. Only their storage records are in scope here.
- Plumbing and infrastructure: web layer, configuration, logging, deployment, UI.

## Capabilities

### New Capabilities
- `platform/foundation`: Core records and persistence constraints. This covers users, articles, comments, tags and the follow, article-tag and favorite association records. It includes required fields, unique keys, referential integrity, timestamps, password digest storage and demo seed data (RULE-007, RULE-008, RULE-009, RULE-010, RULE-011, RULE-017, RULE-018, RULE-036, RULE-037, RULE-038, RULE-040, RULE-041, RULE-043, RULE-061).

### Modified Capabilities

(none)

## Impact

- New persistent schema for the six tables plus the follow association, matching legacy table and column names, unique indexes and foreign keys.
- New demo seed data for development and test environments only.
- All later changes (auth, profiles, articles, comments, favorites, tags) depend on this foundation.
- No external API surface changes. No dependency on existing specs.
