# Design

## Context

See proposal.md - Why. This change lays the persistent data foundation for the Spring Boot port of Conduit. The external contract is the legacy Rails schema: table and column names, unique indexes, foreign keys, and the rows stored. The target architecture (Java 21, Spring Boot 3.3, Gradle modules `core`, `persistence`, `api`) is binding. It places entities in `module:core` and Flyway migrations in `module:persistence`. Flyway owns the schema, and Hibernate runs with `ddl-auto: validate`.

The legacy constraints are a mix of database-level and model-level rules:
- Database-level: unique indexes on `users.username`, `users.email` and `tags.name`. NOT NULL foreign keys on `articles.user_id`, `comments.article_id` and `comments.user_id`. Non-null timestamps on the main tables.
- Model-level: required username, email and password, and password hashing. This comes from `has_secure_password` (RULE-007).
- The join and follow tables (`followers`, `articles_tags`, `articles_users`) carry almost no constraints.

## Goals / Non-Goals

**Goals:**
- Produce a schema whose tables, columns, unique keys and foreign keys match legacy `db/schema.rb`, so stored rows compare 1:1.
- Enforce the legacy required-field and uniqueness rules, and the referential-integrity rules, at the database and domain layers.
- Store only a one-way password digest.
- Provide demo seed data for non-production profiles only.

**Non-Goals:**
- Authentication flow, token handling, profile updates, and the favorite, follow and feed behavior. These are covered by later changes.
- Tightening legacy gaps (email format, password length, case-insensitive uniqueness, constraints on join tables) beyond what the rules state. These are recorded under Open Questions.
- Reproducing Rails mechanisms (ActiveRecord SQL shapes, `has_secure_password` internals, `db:seed` task semantics).

## Decisions

### D1. Target stack: Java 21 / Spring Boot 3.3
The stack is fixed by the operator, so it is not an open choice. The persistence layer uses Spring Data JPA, Flyway and PostgreSQL, as set in the target architecture.

### D2. Flyway `V1` migration mirrors `db/schema.rb`
The contract is the stored rows and the legacy table and column names (RULE-008, 009, 010, 011, 017, 018, 040). A single hand-written V1 migration that mirrors the legacy schema reproduces the unique indexes, NOT NULL columns and foreign keys exactly.
- *Alternative:* let Hibernate generate the DDL. Rejected, because generated names and constraints would drift from legacy and `validate` could not guard against it.
- *Alternative:* port the Rails migrations one by one. Rejected, because only the final schema is the contract and the history adds nothing.

### D3. Foreign keys without cascade
The three foreign keys (articles→users, comments→articles, comments→users) are declared with no ON DELETE action, so deleting a referenced row is blocked (RULE-010, 011, 018). Domain services that delete articles or users must remove dependants explicitly. A cascade would change observable delete behavior.

### D4. Join and follow tables stay minimal
`followers`, `articles_tags` and `articles_users` are created as legacy defines them: no timestamps, no foreign keys, and non-unique indexes (RULE-036, 037, 038, 040). Duplicate and orphan prevention is left to the application layer in later changes. Adding constraints here would go beyond the contract and could reject rows legacy accepts. The malformed `%i[:article_id, :tag_id]` index is not copied. The V1 migration declares a plain, non-unique composite index on `(article_id, tag_id)`, which is the evident intent (see Open Questions).

### D5. Password handling behind a core interface
Only a `password_digest` string is stored (RULE-043). A core `PasswordEncoder` interface is backed by BCrypt, and the domain rejects a blank username, email or password on save (RULE-007). Hashing is done in the domain service, not in the entity. The password confirmation check is applied only when a confirmation is supplied.
- *Alternative:* add a database NOT NULL on username, email and `password_digest`. Rejected for now. Legacy leaves the columns nullable, and the requirement is a model-level check.

### D6. Timestamps through JPA auditing
The main tables get `created_at` and `updated_at`, both NOT NULL, set by `@CreatedDate` and `@LastModifiedDate` in UTC (RULE-040). The follow and join tables get none.

### D7. Seed data via a profile-gated runner
The three demo users (John, Steve, Jenna) are created by an `ApplicationRunner` that is active only in the `dev` and `test` profiles (RULE-041). Unlike the Rails seed, the runner is idempotent. It skips users that already exist, and does not rely on silent validation failure. The shared seed password comes from configuration or test resources, not from production code paths.

### D8. Optional profile fields
`users.image` and `users.bio` are nullable. The bio is mapped as unbounded `text` (RULE-061).

## Risks / Trade-offs

- [Duplicate follows, favorites and article-tag pairs are possible at the database level] → Match legacy for parity. Enforce in domain services in later changes, and resolve the open questions before adding constraints.
- [Case-sensitive uniqueness depends on collation] → Use the PostgreSQL default and document it. Do not add normalisation until the SME answers.
- [Nullable username, email, digest and comment body] → Domain validation covers users. Comments keep a nullable body to match legacy.
- [Blocked deletes caused by the missing cascade] → Services delete dependants in an explicit order within one transaction.
- [Seed accounts with a known password] → Profile-gated to `dev` and `test`, so they never run in the default profile.
- [Making the seed idempotent differs from legacy] → The stored rows are the same on a first run. Only the repeat-run behavior is cleaner.

## Rule Details

- RULE-007 → User required fields → app/models/user.rb:6-7
- RULE-008 → Unique username → db/migrate/20221220075745_create_users.rb:13-13
- RULE-009 → Unique email → db/migrate/20221220075745_create_users.rb:14-14
- RULE-010 → Article belongs to a required author → db/migrate/20230104113934_create_articles.rb:8-8
- RULE-011 → Referential integrity for articles and comments → db/schema.rb:74-76
- RULE-017 → Unique tag name → db/migrate/20230105013511_create_tags.rb:9-9
- RULE-018 → Comment requires an article and an author → db/migrate/20230106035813_create_comments.rb:5-6
- RULE-036 → Follow relationship record → db/migrate/20230103085447_create_join_table_followers.rb:3-11
- RULE-037 → Article-tag association → db/migrate/20230105020019_create_join_table_articles_tags.rb:3-5
- RULE-038 → Article favorites (article-user association) → db/migrate/20230105054435_create_join_table_articles_users.rb:3-5
- RULE-040 → Record creation and update timestamps → db/schema.rb:20-21
- RULE-041 → Seed demo users → db/seeds.rb:1-5
- RULE-043 → Password stored as a digest → db/migrate/20221220075745_create_users.rb:6-6
- RULE-061 → Optional profile image and bio → db/migrate/20221220075745_create_users.rb:15-16

## Open Questions

- **Target stack:** Decided (Java 21 / Spring Boot 3.3, D1). No open question.
- RULE-007 (Medium), suspected defect: `validates :password` presence applies on every save, so updating a user without the virtual password attribute fails. There is no email format or password length check. Should email format and a minimum password length be added? How are profile updates done without a password?
- RULE-008 (Medium): Should usernames be compared case-insensitively? Should a blank or NULL username be rejected at the database level? The column is nullable.
- RULE-009 (Medium): Is email unique case-insensitively? Is it lowercased before saving? NULL emails are not blocked by the schema.
- RULE-010 (Medium): The panel questioned the edge-case wording. The foreign-key claim holds, but the statement that a user with articles cannot be deleted needs re-verification against the schema.
- RULE-017 (Medium): Should tag names be normalised for case? A NULL name is allowed.
- RULE-018 (Medium), suspected defect: The comment body is nullable, so an empty comment is allowed at the database level. Should it be required? The panel demoted this rule from P0.
- RULE-036 (Medium), suspected defect: No uniqueness, NOT NULL or foreign keys on `followers`, so duplicate follows, self-follows and orphan rows are possible. Is prevention enforced in application code? Should deleting a user remove their follow rows?
- RULE-037 (Medium), suspected defect: The index is declared as `%i[:article_id, :tag_id]`, which is likely malformed, and it is not unique. Does the migration run as intended? Should duplicate article-tag pairs be blocked? Was a unique composite index intended? D4 provisionally uses a plain composite index.
- RULE-038 (Low): Does `articles_users` represent favorites? Is a duplicate user-article pair prevented in application code, given the non-unique index and the lack of foreign keys? Should a favorite be unique per user and article?
- RULE-043 (Medium): Is a password required at the model level? The schema allows a NULL digest. Is `has_secure_password` used, and does it enforce presence and a minimum length?
- RULE-041 (High), suspected defect: The seed uses a shared, easily guessed password (se****). It is harmless in development but a risk if run in production. This design limits it to `dev` and `test`.
