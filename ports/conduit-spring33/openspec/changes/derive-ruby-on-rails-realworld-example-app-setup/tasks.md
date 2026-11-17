# Tasks

Assumptions carried from design.md Open Questions (not resolved with an SME; revisit before archive): relational database with Flyway migrations and Spring Data JPA (D1); create-only uniqueness kept (D3); no foreign keys or uniqueness added to the relationship tables (D5); fail-fast on a missing signing secret (D9).

Parity command used in every group: `python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup`

## 1. Project scaffold and persistence baseline

- [x] 1.1 Initialise a Gradle project for Java 21 and Spring Boot 3.3 with web, data-jpa, validation, security-crypto, Flyway and a PostgreSQL driver, plus Testcontainers for tests. Verify with `./gradlew build` succeeding on a clean checkout.
- [x] 1.2 Create the base migration for users, articles, comments, tags, followers, articles_tags and articles_users. Create the matching JPA entities (User, Article, Comment, Tag) with no behavior rules yet. Pin the database engine and collation in the build and test configuration. Verify with a Testcontainers test that applies the migrations to an empty database and loads the entity mappings without error.
- [x] 1.3 Add a CI workflow that runs `./gradlew build` on push and pull request. Add an application smoke test that boots the context. Verify with `./gradlew test --tests '*SmokeTest'` passing locally and the CI workflow file present and green on its first run.

## 2. User requires username, email and password (RULE-009)

- [x] 2.1 Write tests from tests/test-plan.md for the blank username, blank email, blank password and mismatched confirmation scenarios. Run `./gradlew test --tests '*UserValidationTest'` and verify all fail (red).
- [x] 2.2 Add Bean Validation to the User model for required username, email and password, and confirmation matching on registration. Verify the scenarios are rejected and no user row is persisted.
- [x] 2.3 Re-run `./gradlew test --tests '*UserValidationTest'`, record each test-plan row green with that command, and run the parity harness. Verify the harness exits 0.

## 3. Email and username unique on registration (RULE-010)

- [x] 3.1 Write tests for the duplicate email and duplicate username on-create scenarios. Run `./gradlew test --tests '*UserUniquenessTest'` and verify they fail (red).
- [x] 3.2 Implement create-time uniqueness validation for email and username, applied on create only (D3). Verify the account is not created on a duplicate.
- [x] 3.3 Re-run the tests, record the rows green with the command, and run the parity harness. Verify the harness exits 0.

## 4. Storage rejects duplicate user email (RULE-011)

- [x] 4.1 Write a Testcontainers test that writes two users with the same email directly through the repository, bypassing validation. Run it and verify it fails (red).
- [x] 4.2 Add a unique index on the users email column in the migration. Verify the second write raises a unique-index violation.
- [x] 4.3 Re-run the test, record the row green with the command, and run the parity harness. Verify the harness exits 0.

## 5. Article must belong to an author (RULE-012)

- [x] 5.1 Write tests for an article with no user, an article with an unknown user, and deleting a user who has articles. Run them and verify they fail (red).
- [x] 5.2 Make articles.user_id NOT NULL with a foreign key to users and no cascade. Verify the three scenarios with the tests.
- [x] 5.3 Re-run the tests, record the rows green with the command, and run the parity harness. Verify the harness exits 0.

## 6. Article requires title, description and body (RULE-014)

- [x] 6.1 Write tests for a blank title on create, a blank body on update, and a missing description. Each must expect a per-field error. Run them and verify they fail (red).
- [x] 6.2 Add required-field validation on the Article model, applied on create and update. Verify each missing field yields its own error and nothing is saved.
- [x] 6.3 Re-run the tests, record the rows green with the command, and run the parity harness. Verify the harness exits 0.

## 7. Article title unique on creation (RULE-015)

- [x] 7.1 Write a test that creates an article with an existing title and expects validation to fail. Run it and verify it fails (red).
- [x] 7.2 Add create-only title uniqueness validation (D3). Verify the duplicate article is not created.
- [x] 7.3 Re-run the test, record the row green with the command, and run the parity harness. Verify the harness exits 0.

## 8. Comment body required on creation (RULE-016)

- [x] 8.1 Write a test that creates a comment with a blank body and expects validation to fail. Run it and verify it fails (red).
- [x] 8.2 Add create-only body-required validation on Comment. Verify the comment is not created.
- [x] 8.3 Re-run the test, record the row green with the command, and run the parity harness. Verify the harness exits 0.

## 9. Comment belongs to a user and an article (RULE-017)

- [x] 9.1 Write tests for a comment without a user and a comment without an article. Run them and verify they fail (red).
- [x] 9.2 Mark the Comment user and article associations as required (design assumes required). Verify both saves are rejected by validation.
- [x] 9.3 Re-run the tests, record the rows green with the command, and run the parity harness. Verify the harness exits 0.

## 10. Storage rejects duplicate username (RULE-019)

- [x] 10.1 Write a Testcontainers test that writes two users with the same username directly through the repository. Run it and verify it fails (red).
- [x] 10.2 Add a unique index on the users username column. Verify the second write raises a unique-index violation.
- [x] 10.3 Re-run the test, record the row green with the command, and run the parity harness. Verify the harness exits 0.

## 11. Unique tag name (RULE-020)

- [x] 11.1 Write a test that writes two tags with the same name directly through the repository. Run it and verify it fails (red).
- [x] 11.2 Add a unique index on the tags name column. Verify the second write raises a unique-index violation.
- [x] 11.3 Re-run the test, record the row green with the command, and run the parity harness. Verify the harness exits 0.

## 12. Comment must belong to an article and an author (RULE-021)

- [x] 12.1 Write tests for a missing or unknown article reference, a missing or unknown user reference, and deleting an article that has comments. Run them and verify they fail (red).
- [x] 12.2 Make comments.article_id and comments.user_id NOT NULL with foreign keys and no cascade, leaving body nullable at the database level. Verify the three scenarios with the tests.
- [x] 12.3 Re-run the tests, record the rows green with the command, and run the parity harness. Verify the harness exits 0.

## 13. Article-tag and favourite rows require both ids (RULE-022)

- [x] 13.1 Write tests for an article-tag row with a null tag id and a favourite row with a null user id. Run them and verify they fail (red).
- [x] 13.2 Make both id columns NOT NULL on articles_tags and articles_users, with no foreign keys or uniqueness (D5). Do not carry over the malformed index. Verify both null rows are rejected.
- [x] 13.3 Re-run the tests, record the rows green with the command, and run the parity harness. Verify the harness exits 0.

## 14. Follow relationship record (RULE-038)

- [x] 14.1 Write a test that records a follow and expects a row with follower id and following id, plus a check that both columns are indexed. Run it and verify it fails (red).
- [x] 14.2 Create the followers table with nullable follower_id and following_id, an index on each, no foreign keys and no timestamps. Verify the row is stored and lookup by either id succeeds.
- [x] 14.3 Re-run the test, record the row green with the command, and run the parity harness. Verify the harness exits 0.

## 15. Article-tag association (RULE-039)

- [x] 15.1 Write a test that tags an article and expects a row with article id and tag id in the association. Run it and verify it fails (red).
- [x] 15.2 Implement the Article-to-Tag many-to-many mapping over articles_tags. Verify the row is inserted.
- [x] 15.3 Re-run the test, record the row green with the command, and run the parity harness. Verify the harness exits 0.

## 16. Article favourites association (RULE-040)

- [x] 16.1 Write a test that favourites an article and expects a row with article id and user id, plus a check that the (article_id, user_id) pair is indexed. Run it and verify it fails (red).
- [x] 16.2 Implement the Article-to-User favourites mapping over articles_users, with a non-unique composite index on the pair. Verify the row is inserted and the index exists.
- [x] 16.3 Re-run the test, record the row green with the command, and run the parity harness. Verify the harness exits 0.

## 17. Created and updated timestamps (RULE-042)

- [x] 17.1 Write tests that create and then update a user, article, comment and tag, and assert the two times are set and never null. Run them and verify they fail (red).
- [x] 17.2 Enable JPA auditing with NOT NULL created_at and updated_at on the four main tables only. Verify create sets both times and update changes updated_at.
- [x] 17.3 Re-run the tests, record the rows green with the command, and run the parity harness. Verify the harness exits 0.

## 18. Seed demo users (RULE-045)

- [x] 18.1 Write tests for a seed run on an empty store (three users with the listed usernames and emails, shared demo password) and a re-run with an existing demo user (no duplicate, no error). Add a test that the seed does not run under the production profile. Run them and verify they fail (red).
- [x] 18.2 Implement an idempotent seed runner gated to the dev and test profiles that checks for existing users before creating them. Add a code comment that the demo password is not for real environments. Verify the scenarios with the tests.
- [x] 18.3 Re-run the tests, record the rows green with the command, and run the parity harness. Verify the harness exits 0.

## 19. Password stored as digest (RULE-048)

- [x] 19.1 Write a test that saves a user with a password and asserts the stored credential is a bcrypt digest, not the plain text, and that no plaintext column exists. Run it and verify it fails (red).
- [x] 19.2 Add a password_digest column and encode passwords with the bcrypt PasswordEncoder before persisting. Verify the stored value matches the password through the encoder.
- [x] 19.3 Re-run the test, record the row green with the command, and run the parity harness. Verify the harness exits 0.

## 20. Optional profile image and bio (RULE-085)

- [x] 20.1 Write a test that creates and then updates a user with empty image and bio and expects acceptance. Run it and verify it fails (red).
- [x] 20.2 Keep image and bio nullable with no validation. Verify both saves are accepted.
- [x] 20.3 Re-run the test, record the row green with the command, and run the parity harness. Verify the harness exits 0.

## 21. Rails 7.0 framework defaults (RULE-072)

- [x] 21.1 Write tests that boot the context with no override (default applies) and with a profile override of one setting (overridden value applies). Run them and verify they fail (red).
- [x] 21.2 Rely on Spring Boot 3.3 defaults with per-profile overrides, and port no Rails flag set (D8). Verify both boot scenarios with the tests.
- [x] 21.3 Re-run the tests, record the rows green with the command, and run the parity harness. Verify the harness exits 0.

## 22. API-only request pipeline (RULE-057)

- [x] 22.1 Write a test that sends a request and asserts no session, Set-Cookie or flash handling is applied. Run it and verify it fails (red).
- [x] 22.2 Configure a stateless security setup with no HTTP session, cookie or flash handling, CSRF or form login. Verify the response has no session or cookie.
- [x] 22.3 Re-run the test, record the row green with the command, and run the parity harness. Verify the harness exits 0.

## 23. Signing secret source (RULE-047)

- [x] 23.1 Write tests that load the signing component with a configured secret (key equals the secret as a string) and with a blank secret (startup fails per D9). Run them and verify they fail (red).
- [x] 23.2 Bind the signing secret from external configuration or an environment variable, and fail startup when it is blank. Verify both scenarios with the tests.
- [x] 23.3 Re-run the tests, record the rows green with the command, and run the parity harness. Verify the harness exits 0.

## Workflow follow-up

- Get SME answers to the design.md Open Questions, and update the affected groups before archive.
- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
