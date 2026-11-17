# Tasks

## 1. Project scaffold

- [x] 1.1 Initialise the Gradle multi-project build for Java 21 and Spring Boot 3.3 with modules `module:core`, `module:persistence` and `server:api`, and the packages `io.conduit.core`, `io.conduit.persistence` and `io.conduit.api`. Verify with `./gradlew build` succeeding and all three modules listed by `./gradlew projects`.
- [x] 1.2 Add build tooling: a version catalog, the Spring Boot, Spring Data JPA, Flyway, PostgreSQL driver, JUnit 5 and Testcontainers dependencies, and a formatter/lint check. `module:core` may depend only on the Jakarta Persistence API. Verify with `./gradlew check` passing and `./gradlew :module:core:dependencies` showing no Spring Web or Security.
- [x] 1.3 Configure persistence: `spring.datasource.*`, Flyway enabled with an empty `V0` baseline, Hibernate `ddl-auto: validate`, JPA auditing enabled, and the `default`, `dev` and `test` profiles. Verify with the application context starting against PostgreSQL (Testcontainers, or the local `conduit_test` database when no Docker daemon exists) and Flyway reporting the baseline applied.
- [ ] 1.4 Add the CI workflow that runs `./gradlew build` with a PostgreSQL service. Verify with a CI run on the branch that passes.
- [x] 1.5 Add a smoke test (`@SpringBootTest`) that boots the context under the `test` profile and connects to the database. Verify with `./gradlew :server:api:test --tests '*Smoke*'` passing.

## 2. User required fields (RULE-007)

- [x] 2.1 Write the tests from the RULE-007 rows in `tests/test-plan.md`: a blank username, a blank email, a blank password, a mismatched password confirmation, and a valid user saved with its password stored only hashed. Run them and verify they fail (red) with `./gradlew :module:core:test --tests '*UserValidation*'`.
- [x] 2.2 Implement the `User` entity, the core `PasswordEncoder` interface with a BCrypt adapter, and the user domain service. The service rejects blank username, email or password, and applies the confirmation-match check only when a confirmation is supplied. Hashing happens in the service, not in the entity. Verify with the scenario tests for blank fields and mismatched confirmation passing.
- [x] 2.3 Re-run the RULE-007 tests and verify they pass. Record each test-plan row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup` and verify it reports no RULE-007 mismatch.

## 3. Unique username (RULE-008)

- [x] 3.1 Write the persistence tests from the RULE-008 rows in `tests/test-plan.md`: inserting a second user with the same username must be rejected, and the match is exact. Run them with `./gradlew :module:persistence:test --tests '*UniqueUsername*'` and verify they fail (red).
- [x] 3.2 Add the `users` table to the Flyway `V1` migration with a unique index on `users.username`, using the legacy table and column names. Map `User.username` with `@Column`. Verify with the duplicate-username insert raising a unique-index violation and Hibernate `validate` passing.
- [x] 3.3 Re-run the RULE-008 tests and verify they pass. Record each row `green` with the passing command. Run `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup` and verify it is clean for the `users` table.

## 4. Unique email (RULE-009)

- [x] 4.1 Write the persistence tests from the RULE-009 rows in `tests/test-plan.md`: inserting a second user with the same email must be rejected. Run them with `./gradlew :module:persistence:test --tests '*UniqueEmail*'` and verify they fail (red).
- [x] 4.2 Add the unique index on `users.email` to `V1` and map `User.email`. Add no case normalisation, as the design leaves that open. Verify with the duplicate-email insert raising a unique-index violation.
- [x] 4.3 Re-run the RULE-009 tests and verify they pass. Record each row `green` with the passing command. Run `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup` and verify it reports no mismatch.

## 5. Article belongs to a required author (RULE-010)

- [x] 5.1 Write the persistence tests from the RULE-010 rows in `tests/test-plan.md`: an article with a NULL `user_id`, and an article whose `user_id` refers to no user. Both must be rejected. Run `./gradlew :module:persistence:test --tests '*ArticleAuthor*'` and verify they fail (red).
- [x] 5.2 Add the `articles` table to `V1` with `user_id` NOT NULL and a foreign key to `users` with no ON DELETE action. Add the `Article` entity with `@ManyToOne` to `User`. Verify with the NULL author giving a NOT NULL violation and the missing author giving a foreign-key violation.
- [x] 5.3 Re-run the RULE-010 tests and verify they pass. Record each row `green` with the passing command. Run `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup` and verify it reports no mismatch.

## 6. Referential integrity for articles and comments (RULE-011)

- [x] 6.1 Write the persistence tests from the RULE-011 rows in `tests/test-plan.md`: writes referencing a missing user or article are rejected, and deleting a user or article that is still referenced is rejected. Run `./gradlew :module:persistence:test --tests '*ReferentialIntegrity*'` and verify they fail (red).
- [x] 6.2 Declare the foreign keys articles→users, comments→articles and comments→users in `V1` with no cascade. Verify with the delete-of-referenced-row tests raising foreign-key violations. Verify that `articles_tags`, `articles_users` and `followers` have no foreign keys, by inspecting the migrated schema.
- [x] 6.3 Re-run the RULE-011 tests and verify they pass. Record each row `green` with the passing command. Run `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup` and verify it reports no mismatch.

## 7. Unique tag name (RULE-017)

- [x] 7.1 Write the persistence tests from the RULE-017 rows in `tests/test-plan.md`: inserting a second tag with the same name must be rejected. Run `./gradlew :module:persistence:test --tests '*UniqueTag*'` and verify they fail (red).
- [x] 7.2 Add the `tags` table to `V1` with a unique index on `tags.name`, and add the `Tag` entity. Verify with the duplicate-name insert raising a unique-index violation.
- [x] 7.3 Re-run the RULE-017 tests and verify they pass. Record each row `green` with the passing command. Run `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup` and verify it reports no mismatch.

## 8. Comment requires an article and an author (RULE-018)

- [x] 8.1 Write the persistence tests from the RULE-018 rows in `tests/test-plan.md`: a comment with a NULL `article_id` or `user_id` is rejected, a comment referencing a missing row is rejected, and a comment with a NULL body is accepted. Run `./gradlew :module:persistence:test --tests '*CommentRequires*'` and verify they fail (red).
- [x] 8.2 Add the `comments` table to `V1` with `article_id` and `user_id` NOT NULL, foreign keys to `articles` and `users`, and a nullable text `body`. Add the `Comment` entity. Verify with the NULL and missing-reference inserts being rejected.
- [x] 8.3 Re-run the RULE-018 tests and verify they pass. Record each row `green` with the passing command. Run `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup` and verify it reports no mismatch.

## 9. Follow relationship record (RULE-036)

- [x] 9.1 Write the persistence tests from the RULE-036 rows in `tests/test-plan.md`: recording a follow stores a row with `follower_id` and `following_id`, and the table has no timestamp columns. Run `./gradlew :module:persistence:test --tests '*Followers*'` and verify they fail (red).
- [x] 9.2 Add the `followers` table to `V1` with nullable integer `follower_id` and `following_id`, a non-unique index on each, no foreign keys and no timestamps. Map the follow relationship in `module:core`. Verify with the stored-row test passing and the schema inspection showing no timestamp columns.
- [x] 9.3 Re-run the RULE-036 tests and verify they pass. Record each row `green` with the passing command. Run `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup` and verify it reports no mismatch.

## 10. Article-tag association (RULE-037)

- [x] 10.1 Write the persistence tests from the RULE-037 rows in `tests/test-plan.md`: tagging an article stores a row with `article_id` and `tag_id`, and a NULL in either column is rejected. Run `./gradlew :module:persistence:test --tests '*ArticlesTags*'` and verify they fail (red).
- [x] 10.2 Add the `articles_tags` table to `V1` with both columns NOT NULL, no primary key, no timestamps, and a plain non-unique composite index on `(article_id, tag_id)`, as set in the design. Map the association in `module:core`. Verify with the stored-row test passing.
- [x] 10.3 Re-run the RULE-037 tests and verify they pass. Record each row `green` with the passing command. Run `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup` and verify it reports no mismatch.

## 11. Article favorites association (RULE-038)

- [x] 11.1 Write the persistence tests from the RULE-038 rows in `tests/test-plan.md`: linking a user to an article stores a row with `article_id` and `user_id`, and a NULL in either column is rejected. Run `./gradlew :module:persistence:test --tests '*ArticlesUsers*'` and verify they fail (red).
- [x] 11.2 Add the `articles_users` table to `V1` with both columns NOT NULL, a non-unique composite index, no foreign keys and no timestamps. Map the association in `module:core`. Verify with the stored-row test passing.
- [x] 11.3 Re-run the RULE-038 tests and verify they pass. Record each row `green` with the passing command. Run `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup` and verify it reports no mismatch.

## 12. Record creation and update timestamps (RULE-040)

- [x] 12.1 Write the persistence tests from the RULE-040 rows in `tests/test-plan.md`: `created_at` and `updated_at` are set on create and update for users, articles, comments and tags, and the three association tables have no timestamp columns. Run `./gradlew :module:persistence:test --tests '*Timestamps*'` and verify they fail (red).
- [x] 12.2 Add `created_at` and `updated_at` NOT NULL columns to the four main tables in `V1`. Apply `@CreatedDate` and `@LastModifiedDate` through an auditing base class in UTC. Verify with the timestamp tests passing and the join tables staying without timestamps.
- [x] 12.3 Re-run the RULE-040 tests and verify they pass. Record each row `green` with the passing command. Run `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup` and verify it reports no mismatch.

## 13. Seed demo users (RULE-041)

- [x] 13.1 Write the tests from the RULE-041 rows in `tests/test-plan.md`: under the `test` profile the runner creates John, Steve and Jenna with the listed emails and hashed passwords. Also test that the runner is inactive in the `default` profile and creates no duplicates on a second run. Run `./gradlew :server:api:test --tests '*SeedUsers*'` and verify they fail (red).
- [x] 13.2 Implement an `ApplicationRunner` active only in the `dev` and `test` profiles. It creates the three users through the user service and skips users that already exist. Read the shared seed password from configuration or test resources, and keep it out of production code paths. Verify with the seed tests passing.
- [x] 13.3 Re-run the RULE-041 tests and verify they pass. Record each row `green` with the passing command. Run `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup` and verify the seeded rows match.

## 14. Password stored as a digest (RULE-043)

- [x] 14.1 Write the tests from the RULE-043 rows in `tests/test-plan.md`: after a user is registered, the `password_digest` column holds a BCrypt hash that differs from the plain password, and no column holds the plain password. Run `./gradlew :module:persistence:test --tests '*PasswordDigest*'` and verify they fail (red).
- [x] 14.2 Add a nullable string `password_digest` column to `users` in `V1` and map it on `User`, with no plain-password field persisted. Write the digest through the `PasswordEncoder` in the user service. Verify with the stored row holding only the digest, and the encoder matching the original password.
- [x] 14.3 Re-run the RULE-043 tests and verify they pass. Record each row `green` with the passing command. Run `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup` and verify it reports no mismatch.

## 15. Optional profile image and bio (RULE-061)

- [x] 15.1 Write the persistence tests from the RULE-061 rows in `tests/test-plan.md`: a user saved without image or bio stores NULL in both, and a bio far longer than 255 characters is stored intact. Run `./gradlew :module:persistence:test --tests '*ProfileFields*'` and verify they fail (red).
- [x] 15.2 Add nullable `image` (string) and `bio` (unbounded `text`) columns to `users` in `V1` and map them on `User`. Verify with the NULL-storage and long-bio tests passing, and Hibernate `validate` passing.
- [x] 15.3 Re-run the RULE-061 tests and verify they pass. Record each row `green` with the passing command. Run `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup` and verify it reports no mismatch.

## 16. Integration check

- [x] 16.1 Run `./gradlew clean build` from a fresh PostgreSQL database and verify that the Flyway `V1` migration applies, Hibernate `validate` passes, and all tests are green.
- [x] 16.2 Run `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup` over the whole change and verify there are no table, column, unique-key or foreign-key differences from the legacy schema.
