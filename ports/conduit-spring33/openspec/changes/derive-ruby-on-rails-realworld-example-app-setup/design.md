# Design

## Context

This change makes the legacy foundation explicit: core tables, required fields, ownership links, uniqueness guarantees, credential digest storage, timestamps, demo seed data, and minimal startup configuration. See proposal.md - Why for motivation.

The legacy system spreads these guarantees across three layers: model-level validations (users, articles, comments), database constraints from migrations (NOT NULL, unique indexes, foreign keys), and boot configuration (API-only, Rails 7.0 defaults, signing secret). The layers do not always agree. Some guarantees exist only in the model (uniqueness on create only), some only in the database (comment/article foreign keys, join-table NOT NULL), and the relationship tables (followers, articles_tags, articles_users) have almost no constraints.

The target stack is Java 21 with Spring Boot 3.3, as set by the operator. The legacy Rails mechanisms (has_secure_password, load_defaults, api_only, secret_key_base) have no direct equivalents, so the design maps behavior and does not port mechanisms.

## Goals / Non-Goals

**Goals:**
- Preserve the legacy observable behavior for required fields, uniqueness, ownership links and digest-only credential storage.
- Keep both enforcement layers (application validation and database constraint) where the legacy system had them, so failures surface the same way.
- Provide a stateless, API-only service skeleton with a required signing secret.
- Provide non-production demo seed data.

**Non-Goals:**
- Authentication and token flows, endpoints, and authorization (later capabilities).
- Fixing legacy gaps silently. Gaps are recorded under Open Questions and need an SME decision before the behavior changes.
- Reproducing Rails-specific artifacts such as the `load_defaults 7.0` flag set or the Rails migration file names.

## Decisions

**D1. Target stack: Java 21, Spring Boot 3.3 (given by the operator, binding).** Persistence technology is not fixed by the rules. A relational database with schema migrations (for example Flyway) and Spring Data JPA with Bean Validation is the working assumption, because the rules depend on NOT NULL, foreign-key and unique-index semantics. The exact database and migration tool are not decided here (see Open Questions).

**D2. Two-layer enforcement.** Required-field and create-time uniqueness checks (RULE-009, RULE-010, RULE-014, RULE-015, RULE-016, RULE-017) are application validations. Unique indexes, NOT NULL and foreign keys (RULE-011, RULE-012, RULE-019, RULE-020, RULE-021, RULE-022) are schema constraints. Both are kept because the legacy behavior depends on each. Alternative considered: database-only constraints. Rejected because model-level validation produces per-field errors (RULE-014) that a constraint violation does not.

**D3. Create-only uniqueness is preserved as legacy behavior pending an SME answer.** RULE-010 and RULE-015 check uniqueness only on create. The design reproduces this and does not silently tighten it. The database unique indexes on email, username and tag name still apply on update (RULE-011, RULE-019, RULE-020). Article title has no database index in the cited rules, so update-time duplicates remain possible. Alternative: enforce uniqueness on every save. This is safer but changes behavior, so it waits for an SME decision.

**D4. Password stored only as a one-way digest.** The users table has a single password_digest column (RULE-048). A Spring Security `PasswordEncoder` with bcrypt matches the legacy bcrypt scheme and keeps existing digests usable if data is migrated. The plaintext is never persisted. Alternatives (argon2, pbkdf2) are stronger or comparable, but bcrypt keeps compatibility.

**D5. Join and relationship tables mirror legacy constraints, no more.** The followers, articles_tags and articles_users tables get the legacy shape (RULE-022, RULE-038, RULE-039, RULE-040). Only the NOT NULL rules cited for article-tag and favourite rows are required. No foreign keys or uniqueness are added until the SME answers, because adding them would change behavior. The malformed articles_tags index (RULE-039, RULE-022) is not carried over. The intended index is an open question.

**D6. Automatic timestamps on the main records.** created_at and updated_at are NOT NULL and set by the persistence layer (RULE-042), for example with JPA auditing. The followers and join tables get none, as in legacy.

**D7. Optional profile fields.** Image and bio are nullable with no validation (RULE-085).

**D8. Stateless API-only pipeline.** Spring MVC with no HTTP session, cookie or flash handling (stateless session policy, no CSRF or form-login machinery) matches RULE-057. RULE-072 (Rails 7.0 defaults) has no Java counterpart. The Spring Boot 3.3 defaults take its place, and no Rails flag is ported.

**D9. Signing secret is required configuration, and startup fails if it is absent.** RULE-047 reads the application secret and, when absent, silently signs with an empty key. The design requires the secret to come from external configuration or an environment variable and fails fast when it is blank. This is a deliberate deviation, because an empty signing key cannot be a valid behavior to preserve. It is flagged under Open Questions so an SME can confirm it. Alternative: reproduce the silent empty key. Rejected as a security hazard.

**D10. Seed data is profile-gated.** The three demo users (RULE-045) load only under a dev or test profile, never in production. Seeding is idempotent by checking for existing users instead of relying on silent validation failure. The shared demo password is hard-coded demo data and is not to be reused in any real environment.

## Risks / Trade-offs

- [Update paths bypass uniqueness and required-password checks differently] → Keep legacy create-only behavior until the SME answers. Unique indexes still backstop email, username and tag name.
- [Requiring password on every save would break profile edits (RULE-009)] → Apply the password requirement on registration. Whether updates must resupply it is an open question, and later account capabilities must follow the answer.
- [Relationship tables allow duplicates, orphans, nulls and self-follows] → Accept for parity. Record in Open Questions, and later social capabilities must handle duplicates defensively.
- [Failing fast on a missing signing secret differs from legacy] → Documented in D9, and low impact because it only affects misconfigured environments.
- [Demo seed credentials in a non-production profile] → Profile gating and a documented warning.
- [Case sensitivity of unique email and username depends on the database] → Choose the database and collation deliberately and record it with the task breakdown.
- [Dropping the malformed index loses nothing functional] → The legacy index gave no lookup benefit.

## Rule Details

- RULE-009 → User requires username, email and password → app/models/user.rb:6-7
- RULE-010 → Email and username unique on registration → app/models/user.rb:8-8
- RULE-011 → Unique email → db/migrate/20221220075745_create_users.rb:14-14
- RULE-012 → Article must belong to an author → db/migrate/20230104113934_create_articles.rb:8-8
- RULE-014 → Article requires title, description and body → app/models/article.rb:4-4
- RULE-015 → Article title unique on creation → app/models/article.rb:5-5
- RULE-016 → Comment body required on creation → app/models/comment.rb:2-2
- RULE-017 → Comment belongs to a user and an article → app/models/comment.rb:4-5
- RULE-019 → Unique username → db/migrate/20221220075745_create_users.rb:13-13
- RULE-020 → Unique tag name → db/migrate/20230105013511_create_tags.rb:9-9
- RULE-021 → Comment must belong to an article and an author → db/migrate/20230106035813_create_comments.rb:5-6
- RULE-022 → Article, tag and favourite join rows require both ids → db/schema.rb:26-36
- RULE-038 → Follow relationship record → db/migrate/20230103085447_create_join_table_followers.rb:3-11
- RULE-039 → Article-tag association → db/migrate/20230105020019_create_join_table_articles_tags.rb:3-5
- RULE-040 → Article favorites association → db/migrate/20230105054435_create_join_table_articles_users.rb:3-5
- RULE-042 → Created/updated timestamps → db/migrate/20221220075745_create_users.rb:10-10
- RULE-045 → Seed demo users → db/seeds.rb:1-5
- RULE-047 → Signing secret source → app/controllers/concerns/json_web_token.rb:6-6
- RULE-048 → Password stored as digest → db/migrate/20221220075745_create_users.rb:6-6
- RULE-085 → Optional profile image and bio → db/migrate/20221220075745_create_users.rb:15-16
- RULE-072 → Rails 7.0 framework defaults → config/application.rb:12-12
- RULE-057 → API-only request pipeline → config/application.rb:25-25

## Open Questions

- **Target stack details (open):** Java 21 / Spring Boot 3.3 is fixed. The database engine, migration tool and persistence library are not fixed by the rules. Confirm the working assumption in D1.
- **RULE-009 (Medium), suspected defect:** Requiring the password on every save makes later updates of a loaded user fail unless the password is resupplied. No minimum password length or email format is enforced. SME question: Must users resupply their password to update their profile? Are there password length or email format requirements?
- **RULE-010 (Medium), suspected defect:** Uniqueness is not checked on update, so a profile edit can duplicate another user's email or username unless a database index covers it. RULE-011 and RULE-019 show unique indexes on email and username, which likely cover this. SME question: Is a database unique index on email and username in effect for updates? Should model-level uniqueness also apply on update?
- **RULE-012 (Medium):** Confirm the behavior at db/schema.rb:74-74 (NOT NULL and foreign key on articles.user_id, with no cascade, so deleting a user who has articles is blocked).
- **RULE-015 (Medium), suspected defect:** Title uniqueness is skipped on update, and the slug is regenerated from the title on every save, so two articles can end up with the same slug. The priority was demoted from P0 by the panel. SME question: Confirm the priority, and decide whether titles and slugs must be unique on update.
- **RULE-014 (High, priority note):** The panel demoted this from P0. Confirm the priority with an SME.
- **RULE-017 (Medium):** Is belongs_to_required_by_default enabled in the app config? The models alone do not show it. The design assumes required.
- **RULE-019 (High, priority note):** The panel demoted this from P0 as the database backstop for the model rule. Confirm the priority with an SME.
- **RULE-021 (Medium):** The panel demoted this from P0. The body is nullable and there is no cascade, so deleting an article or user that has comments is blocked. Confirm the priority and the no-cascade behavior with an SME.
- **RULE-022 (Medium), suspected defect:** The articles_tags index at db/schema.rb:29 looks like a malformed expression index on literal strings and gives no lookup benefit or uniqueness. There are no foreign keys, and duplicate pairs and orphans are allowed. SME question: Should an article carry the same tag, or be favourited by the same user, more than once? Was the index meant to be a composite index on the two columns?
- **RULE-038 (Medium), suspected defect:** The followers table has no foreign keys, nullable ids and no unique index on the pair. This allows duplicate follows, self-follows, null rows and orphans. The panel demoted this from P0. Confirm the priority and whether these should be prevented.
- **RULE-039 (Medium), suspected defect:** The index is declared as `%i[:article_id, :tag_id]`, so the colons and commas become part of the symbol names. The result is a malformed definition. SME question: Did this migration run successfully, and what does db/schema.rb show for the articles_tags index?
- **RULE-040 (Low):** Only the table name supports reading articles_users as favourites. SME question: Does articles_users represent favorites, and is a duplicate favourite blocked in the application?
- **RULE-045 (High), suspected defect:** A shared, weak, hard-coded demo password is seeded, and User.create fails silently on validation errors. The design limits the seed to non-production profiles. Confirm that is acceptable.
- **RULE-047 (Medium), suspected defect:** A missing secret_key_base silently becomes an empty signing key, and Rails.application.secrets is deprecated. D9 deviates by failing fast. SME question: Is the secret always set in every environment? Is the same key used for sessions, and should tokens have a separate key?
- **RULE-048 (Medium):** The password_digest column is nullable, so the database does not require a password. SME question: Is password presence enforced in the application layer (has_secure_password), as RULE-009 implies?
