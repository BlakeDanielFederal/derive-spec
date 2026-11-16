# Proposal

## Why

The rebuilt system needs a stable data and startup foundation before any feature (accounts, articles, comments, tags, follows, favourites) can work. The legacy system defines this foundation implicitly, spread across migrations, model validations, seed data and boot configuration. This change makes it explicit as a behavior contract so later capabilities can build on it.

## What Changes

- Define the core records and their required fields, ownership links and uniqueness guarantees:
  - **Users**: username, email and password are required (RULE-009). Email and username must be unique at registration (RULE-010) and are also protected by storage-level uniqueness (RULE-011, RULE-019). Profile image and bio are optional (RULE-085).
  - **Credentials**: only a one-way digest of the password is stored, never the password itself (RULE-048).
  - **Articles**: each has an author (RULE-012). Title, description and body are required (RULE-014). Title is unique at creation (RULE-015).
  - **Comments**: each belongs to an article and an author (RULE-017, RULE-021). Body is required at creation (RULE-016).
  - **Tags**: tag names are unique (RULE-020).
  - **Relationship records**: follows between users (RULE-038), article-tag links (RULE-039) and article favourites (RULE-040). Article-tag and favourite rows require both ids (RULE-022).
  - **Timestamps**: created and updated times are recorded automatically on the main records (RULE-042).
- Provide demo seed data of three users that share one demo password (RULE-045). This is for non-production use only.
- Define the minimal startup behavior:
  - The service exposes an API-only request pipeline with no browser session, cookie or flash handling (RULE-057).
  - The service applies the baseline framework defaults of the legacy version (RULE-072).
  - Tokens are signed with the application's configured secret (RULE-047).
- Carry known legacy gaps into the design notes rather than the requirements. These include:
  - Uniqueness is not re-checked on update (RULE-010, RULE-015).
  - No password length or email format rules apply (RULE-009).
  - Follow, tag and favourite links have no duplicate or orphan protection (RULE-022, RULE-038, RULE-039, RULE-040).
  - A missing signing secret silently becomes an empty key (RULE-047).
  - The article-tag index definition looks malformed (RULE-039).

**Out of scope**: authentication and token flows, endpoints and request handling, authorization of comments and articles, UI, deployment and infrastructure, and the choice of persistence or framework technology.

## Capabilities

### New Capabilities
- `platform/foundation`: Core record definitions, required fields, ownership links, uniqueness guarantees, credential digest storage, automatic timestamps, demo seed data, and minimal API-only startup and signing-secret configuration (RULE-009, RULE-010, RULE-011, RULE-012, RULE-014, RULE-015, RULE-016, RULE-017, RULE-019, RULE-020, RULE-021, RULE-022, RULE-038, RULE-039, RULE-040, RULE-042, RULE-045, RULE-047, RULE-048, RULE-057, RULE-072, RULE-085).

### Modified Capabilities

None. No specs exist yet under `openspec/specs/`.

## Impact

- **Data model**: new schema for users, articles, comments, tags, follows, article-tag links and favourites, on the Java 21 / Spring Boot 3.3 target stack.
- **Startup configuration**: API-only service setup and a required signing secret.
- **Seed data**: three demo users for development and test only.
- **Dependencies**: every later capability (accounts, articles, comments, tags, social features) depends on this foundation.
- **Open questions for SMEs** (recorded in design.md): whether profile updates must resupply the password, whether uniqueness must hold on update, and whether duplicate follows, tags or favourites are allowed.
