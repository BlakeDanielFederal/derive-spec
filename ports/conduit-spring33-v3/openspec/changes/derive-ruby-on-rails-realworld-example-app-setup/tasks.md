# Tasks

Conventions for every rule group: write the tests named by the matching rows in `tests/test-plan.md` and run them red; implement; rerun, record each row `green` with the exact command that passed, and run the parity harness `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup`.

No open question in design.md changes what gets built. Each group implements the legacy behavior as specified, and the suspected defects stay open for an SME. The exceptions are the two choices design.md already makes: atomic tag sync (D4) and seeding limited to `dev` and `test` (D6). The `V1` migration is unreleased, so each group adds its own tables to `V1__` instead of adding later migrations.

## 1. Project scaffold

- [x] 1.1 Initialise the Gradle multi-project (Java 21, Spring Boot 3.3) with `module:core`, `module:persistence` and `server:api`, dependencies pointing api → core ← persistence, and the packages `io.conduit.core`, `io.conduit.persistence` and `io.conduit.api`. Verify that `./gradlew build` succeeds and that `module:core` has no Spring Web or Security dependency (`./gradlew :module:core:dependencies`).
- [x] 1.2 Add build tooling: a version catalog, formatter and static-analysis plugins, and the test dependencies (JUnit 5, `@DataJpaTest`, Testcontainers with a fallback to the local `conduit_test` PostgreSQL). Verify that `./gradlew check` runs and passes with an empty test suite.
- [x] 1.3 Configure persistence: Flyway with an empty `V1__` migration, Hibernate `ddl-auto=validate`, PostgreSQL datasource properties, JPA auditing in UTC, and the `default`, `dev` and `test` profiles. Verify that the application context starts against PostgreSQL and Flyway reports V1 applied.
- [x] 1.4 Add the single `@RestControllerAdvice` skeleton with a domain validation exception mapped to 422 and a field-to-messages map, and an unexpected-exception mapping to a generic 500. Verify with a `@WebMvcTest` that a thrown validation exception returns 422 with the field map.
- [x] 1.5 Add CI (build, `check` and the parity harness command) and a smoke test that boots the app. Verify that the CI workflow runs green on a branch and that `./gradlew :server:api:test --tests '*Smoke*'` passes.

## 2. Application models share one abstract base (RULE-044)

This group comes first because every entity extends the base.

- [x] 2.1 Write the persistence test: an entity extending the shared base is persisted and loaded with its audit fields populated, and the base has no table of its own. Run it and confirm it fails.
- [x] 2.2 Implement the `@MappedSuperclass` base in `module:core` with the common audit fields (created and updated times, UTC). Verify that the test passes, that `hibernate validate` shows no table for the base, and that the parity harness is run.

## 3. User required fields and uniqueness (RULE-006)

- [x] 3.1 Write tests for the scenarios: blank username, blank email, blank password, duplicate email on create and duplicate username on create. Each must give a validation failure and HTTP 422 with errors, and uniqueness must be create-only. Run them and confirm they fail.
- [x] 3.2 Add the `users` table to `V1__` and implement the `User` entity and domain validation. Presence of username, email and the supplied password is checked, and uniqueness is checked on create only. Do not add format, length or case rules. Verify that the tests pass through the 422 mapping, record the rows green and run the parity harness.

## 4. User and follower schema constraints (RULE-014)

- [x] 4.1 Write `@DataJpaTest` tests: a duplicate username or email insert is rejected by the data store, a user without image or bio is stored with empty values, and the followers table stores both ids with an index on each and no pair-unique constraint. Run them and confirm they fail.
- [x] 4.2 Complete the `users` unique indexes, the nullable `image` and `bio` columns, and the `followers` table (nullable ids, two non-unique indexes) in `V1__`. Verify that the tests pass, that Hibernate validate starts clean, and that the parity harness is run.

## 5. Passwords stored only as a digest (RULE-029)

- [x] 5.1 Write tests: registering a user with a password persists only `password_digest`, the stored row contains no plain password and the digest is not equal to the password. Run them and confirm they fail.
- [x] 5.2 Add the core `PasswordEncoder` interface and a BCrypt implementation, plus a transient password on the entity that is never mapped to a column. Verify that the tests pass by inspecting the stored row, then record the rows green and run the parity harness.

## 6. Article requires title, description and body (RULE-009)

- [x] 6.1 Write tests: a blank title, description or body is rejected on create and also on update, with HTTP 422 and errors. Run them and confirm they fail.
- [x] 6.2 Add the `articles` table (without the owner foreign key, which is added in group 12) and the `Article` entity with presence validation on create and update. Verify that the tests pass through the 422 mapping, record the rows green and run the parity harness.

## 7. Article title unique on create (RULE-010)

- [x] 7.1 Write tests: creating an article with a title equal to an existing title gives 422 with errors. Add a characterisation test that documents the legacy behavior that an update to a duplicate title is not rejected by the title check. Run them and confirm they fail.
- [x] 7.2 Implement the create-only title uniqueness check in the article domain service. Verify that the tests pass, record the rows green and run the parity harness.

## 8. Article belongs to its author (RULE-015)

- [x] 8.1 Write service tests with in-memory repository fakes: a valid article submitted by an authenticated user is saved with that user as owner, its tags are synced, and the article is returned. Add a test that the owner reference cannot be empty. Run them and confirm they fail.
- [x] 8.2 Implement a `@Transactional` article creation service in `module:core` that sets the current user as owner, saves the article and then syncs the tags (atomic, per D4). Verify that the tests pass, record the rows green and run the parity harness.

## 9. Slug derived from title (RULE-002)

- [x] 9.1 Write unit tests: the title "How To Train Your Dragon" gives the slug "how-to-train-your-dragon", the slug is regenerated on every save, and two titles that differ only in case or punctuation give the same slug. Run them and confirm they fail.
- [x] 9.2 Implement a parameterize-equivalent slug function (lowercase, non-alphanumerics collapsed to hyphens) applied on every article save. Keep the slug index non-unique. Verify that the tests pass, record the rows green and run the parity harness.

## 10. Tag names are unique (RULE-012)

- [x] 10.1 Write `@DataJpaTest` tests: inserting a tag with a duplicate name is rejected by the data store, and a tag with a null name is accepted. Run them and confirm they fail.
- [x] 10.2 Add the `tags` table with a unique index on `name` (nullable) and the `Tag` entity in `V1__`. Verify that the tests pass, record the rows green and run the parity harness.

## 11. Tags are found or created and attached (RULE-017)

- [x] 11.1 Write service tests: an existing tag name reuses that tag with no new tag created, an unknown name creates and attaches a tag, and tags are never removed on update. Run them and confirm they fail.
- [x] 11.2 Add the `articles_tags` join table (no extra constraints) and implement find-or-create and attach by name in the article service. Verify that the tests pass, record the rows green and run the parity harness.

## 12. Articles and comments require existing owners (RULE-013)

- [x] 12.1 Write `@DataJpaTest` tests: an article with an unknown user id is rejected, a comment with an unknown article id is rejected, and a comment without a user id is rejected. Run them and confirm they fail.
- [x] 12.2 Add the NOT NULL `articles.user_id` with its foreign key, and the `comments` table with NOT NULL `article_id` and `user_id` and their foreign keys, in `V1__`. Add no foreign keys on the join tables. Verify that the tests pass, record the rows green and run the parity harness.

## 13. Comment timestamps recorded automatically (RULE-025)

- [x] 13.1 Write tests: storing a comment sets `created_at` and `updated_at` automatically, and modifying it refreshes `updated_at`. Confirm the comment has no state or soft-delete column. Run them and confirm they fail.
- [x] 13.2 Implement the `Comment` entity on the shared base with auditing. Verify that the tests pass, record the rows green and run the parity harness.

## 14. Favorites stored as article-user pair records (RULE-023)

- [x] 14.1 Write `@DataJpaTest` tests: a favorite stores an article and user pair, and inserting the same pair again is accepted by the data store. Run them and confirm they fail.
- [x] 14.2 Add the `articles_users` join table with a non-unique index on `[article_id, user_id]` and no foreign keys, and map it on the entities. Verify that the tests pass, record the rows green and run the parity harness.

## 15. Follow relationship record (RULE-024)

- [x] 15.1 Write `@DataJpaTest` tests: saving a follow creates a followers row with `follower_id` and `following_id`, and null ids, duplicate pairs and self-follows are not blocked by the data store. Run them and confirm they fail.
- [x] 15.2 Map the follow relationship onto the existing `followers` table with no extra constraints. Verify that the tests pass, record the rows green and run the parity harness.

## 16. Seed demo users (RULE-026)

- [x] 16.1 Write tests: the seed runner on an empty database creates John, Steve and Jenna, running it again does not fail and creates no duplicates, and the runner is absent under the `default` profile. Run them and confirm they fail.
- [x] 16.2 Implement an idempotent `ApplicationRunner` active only in `dev` and `test`. It creates the three users through the normal user creation path, with the shared password taken from non-default profile configuration and skipping existing users. Verify that the tests pass, record the rows green and run the parity harness.

## 17. Foundation integration

- [ ] 17.1 Run a full `./gradlew build` against a fresh PostgreSQL with Flyway `V1` and Hibernate `validate`, plus the parity harness for the whole change. Verify that every row in `tests/test-plan.md` is recorded green with its command, and that the parity harness reports no stored-row or status-code differences.

## Workflow follow-up

- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
