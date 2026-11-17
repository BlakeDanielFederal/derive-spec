# Design

## Context

This change specifies the `platform/foundation` capability: the core records and persistence constraints that every later Conduit feature depends on. See proposal.md (Why, What Changes) for motivation and scope.

The legacy Rails 7.0 app defines this foundation through `db/schema.rb`, the migrations, and a few model and controller lines. The target is Java 21 and Spring Boot 3.3, laid out as in the provided architecture: `module:core`, `module:persistence` and `server:api`. The external contract is the legacy one, which means stored rows with the legacy table and column names and the legacy status codes (422 for validation failures). Everything else is ours to choose.

Two things in the legacy source shape the approach:

- Many guarantees live in the model layer (presence and uniqueness checks on create, slug generation, tag find-or-create) and not in the database. The database is stricter in some places (unique `users.username`, `users.email` and `tags.name`; foreign keys on articles and comments) and looser in others (no constraints at all on `followers`, `articles_users` and `articles_tags`).
- Several behaviors look like defects (see Open Questions). The specs must describe what legacy does. Fixes are not decided here.

**Target stack decision:** Java 21 with Spring Boot 3.3, as given by the operator. The stack choice is settled and not open.

## Goals / Non-Goals

**Goals:**
- Reproduce the legacy table and column names, nullability and indexes through a Flyway `V1` migration, with Hibernate set to `validate`.
- Place each legacy guarantee at the layer where legacy enforces it, so parity tests see the same accept/reject outcomes and the same stored rows.
- Keep the domain core free of Spring Web and Security.
- Load demo data only in `dev` and `test`.

**Non-Goals:**
- Favoriting, following, feed and profile behavior, serialization, routes, authorization and token handling (see proposal.md, Out of scope).
- Fixing the suspected legacy defects. They stay open until an SME decides.
- Reproducing Rails mechanisms (`has_secure_password`, `ApplicationRecord`, ActiveRecord callbacks) beyond their observable effect.

## Decisions

**D1. Schema is a literal mirror of `db/schema.rb`, owned by Flyway.**
RULE-012, RULE-013, RULE-014, RULE-023, RULE-024 and RULE-025 are mostly facts about the schema: which columns are nullable, which indexes are unique, which tables have foreign keys. The contract says stored rows must compare 1:1, so `V1__` reproduces those facts exactly, including the loose ones: nullable `followers` ids, non-unique pair indexes, and no foreign keys on the join tables. Alternative: tighten the schema now (unique pairs, NOT NULL, foreign keys). That is a behavior change that needs an SME decision, and it would make parity tests diverge on duplicate inserts. It is rejected for now and recorded as open questions.

**D2. Validation lives in the domain and in the database, matching legacy placement.**
The presence checks (RULE-006, RULE-009) are domain-level and raise a validation exception. The single `@RestControllerAdvice` maps it to 422 with a field-to-messages map. Uniqueness of user name/email and article title is checked on create only (RULE-006, RULE-010), because legacy does so. The unique indexes still back the user fields and tag names. Alternative: validate uniqueness on update as well. That is a better design but diverges from legacy, so it is deferred to the Open Questions.

**D3. Password digest only, behind a core `PasswordEncoder` interface (RULE-029).**
The entity has a `password_digest` column and no plaintext field is persisted. BCrypt is the implementation, as the architecture says. The presence check applies to the supplied password, so a transient password value is used for create-time validation. Legacy's behavior of failing a save with no password on every save (RULE-006 defect) is not carried into the entity design. Update paths are out of this change, and the question is left open.

**D4. Slug and tag handling are domain-service rules (RULE-002, RULE-015, RULE-017).**
The slug is derived from the title on every save with a parameterize-equivalent transformation (lowercase, non-alphanumerics collapsed to hyphens). The article is created with the authenticated user as its owner. Tags named on the article are found or created by name and attached. Legacy saves the article and then syncs tags without a transaction. The service here is `@Transactional` as the architecture requires, so article save and tag attachment are atomic. This is a deliberate improvement in mechanism, not in observable success behavior. Alternative: copy the non-atomic flow. This is rejected because the architecture binds services to transaction boundaries, and no parity-visible success case is lost.

**D5. Entities map legacy names explicitly; one auditing mechanism replaces `ApplicationRecord` (RULE-025, RULE-044).**
Entities use `@Table` and `@Column` with snake_case names. Timestamps use JPA auditing in UTC. A shared `@MappedSuperclass` base carries the common audit fields and plays the role of the shared model base. The tag-article and favorite join tables are mapped as `articles_tags` and `articles_users` without extra constraints.

**D6. Seed data is an `ApplicationRunner` in `dev` and `test` only (RULE-026).**
Three users (John, Steve, Jenna) are created through the normal user creation path. Legacy skips invalid or duplicate rows silently on rerun, so the runner is idempotent: it skips users that already exist. The shared seed password is configuration for non-production profiles and is never active in the default profile. Alternative: SQL seed in Flyway. This is rejected because it would run in every environment and would store a digest produced outside the encoder.

## Risks / Trade-offs

- [Loose join-table schema allows duplicate favorites, duplicate follows, self-follows and orphan rows] → Mirror legacy as is for parity. Services, owned by later changes, are expected to enforce idempotency. Track tightening as an open question.
- [Uniqueness checked only on create] → An update to a taken email or username reaches the unique index and surfaces as a 500 in legacy. Map the constraint violation consistently in the exception advice once the SME decides the target status.
- [Slug collisions, because titles differing in case or punctuation pass the title check and the slug index is non-unique] → Keep legacy behavior and document it. Lookups by slug may return only one match.
- [Atomic tag sync differs from legacy in failure cases] → Only failure paths differ. Success outputs are identical.
- [Hibernate `validate` fails startup if the migration drifts from the entities] → Parity and `@DataJpaTest` tests against PostgreSQL catch drift early.
- [Shared seed password] → Seeding is gated to `dev` and `test`.

## Rule Details

- RULE-006 → User required fields and uniqueness → app/models/user.rb:6-8
- RULE-009 → Article requires title, description, body → app/models/article.rb:4-4
- RULE-010 → Article title unique on create → app/models/article.rb:5-5
- RULE-012 → Tag names are unique → db/schema.rb:59-59
- RULE-013 → Articles, comments and the users who own them are required and enforced → db/schema.rb:74-76
- RULE-014 → User and follower schema constraints → db/migrate/20221220075745_create_users.rb:3-16
- RULE-015 → Article belongs to an author → app/controllers/articles_controller.rb:25-35
- RULE-023 → Favorites are a join table with no uniqueness → db/schema.rb:32-36
- RULE-024 → Follow relationship record → db/schema.rb:48-53
- RULE-025 → Comment record lifecycle and timestamps → db/migrate/20230106035813_create_comments.rb:3-8
- RULE-026 → Seed demo users → db/seeds.rb:1-5
- RULE-029 → Passwords stored only as a digest → db/schema.rb:65-65
- RULE-044 → Application models share one abstract base → app/models/application_record.rb:1-3
- RULE-002 → Slug derived from title → app/models/article.rb:43-45
- RULE-017 → Tags are find-or-create and attached → app/models/article.rb:16-22

## Open Questions

- RULE-006 (Medium): Should email be validated for format and compared case-insensitively? Is email lowercased or format-checked in the User model? Do the model files add a presence or format validation for username? Legacy has no format, length or case-normalization rules.
- RULE-006 suspected defect: Password presence is validated on every save, so updating a user without a password fails. Uniqueness is not checked on update, so changing to a taken email or username causes a database unique-index error (a 500) instead of a 422. Which status should the target return?
- RULE-010 (Medium) suspected defect: An update can rename an article to a duplicate title, which produces duplicate slugs, and the slug index is not unique. Should renaming to an existing title be rejected? Should slugs be unique?
- RULE-002 (Medium): Should old slugs keep working after a title change? Should slug collisions be prevented? Titles that differ only in case or punctuation give the same slug yet pass the title check.
- RULE-015 (Medium) suspected defect: A request without `tagList` raises NoMethodError on nil after the article is saved. Is `tagList` required? Should tag sync and article save be atomic? D4 makes them atomic, which is pending SME confirmation.
- RULE-017 (Medium): Should updating an article replace its tags? Should orphan tags be cleaned up? Duplicate names in one list may attach the same tag twice because the join table has no unique constraint.
- RULE-023 (Medium) suspected defect: The favorite pair index is not unique, so double favorites are possible. Does the controller prevent duplicate favorites?
- RULE-024 (Medium) suspected defect: Follow rows have no NOT NULL or uniqueness constraint. Does the model or controller block duplicate follows and self-follows?
- RULE-025 (Medium): What should happen to comments when their article or user is deleted? No dependent option appears in the files read, and the foreign keys block the delete.
- RULE-029 (Medium): Does User use `has_secure_password`, and what are the minimum password rules? The seeds imply it, but the model is outside this module's evidence.
- RULE-026 suspected defect: A hardcoded shared password should not be used outside development. D6 limits it to `dev` and `test`. Confirm that this is sufficient.
- RULE-009 priority: P0 was demoted to P1 by the panel as content-completeness validation. Confirm the priority with an SME.
- RULE-013 priority: P0 was demoted by the panel as referential-integrity hygiene. Confirm the priority with an SME.
