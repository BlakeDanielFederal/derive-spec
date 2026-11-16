# Verify — derive-ruby-on-rails-realworld-example-app-setup

Date: 2026-11-16. Stack: Java 21, Spring Boot 3.3.13, Gradle 8.10, PostgreSQL 16.15 (local).

## What was verified

| Check | Command | Result |
|---|---|---|
| Full build, all tests | `./gradlew build` | BUILD SUCCESSFUL, 74 tests, 0 failures, 0 skipped |
| Each test-plan row (37 rows) | the exact per-test command in its Proof column, e.g. `./gradlew test --tests 'io.conduit.user.UserValidationTest.missingUsernameIsRejected'` | each command passed on its own |
| Smoke test (task 1.3) | `./gradlew test --tests '*SmokeTest'` | passed |
| Migrations and entity mappings (task 1.2) | `./gradlew test --tests '*SchemaMigrationTest'` | passed (legacy table/column names, PostgreSQL 16, UTF8, `C.UTF-8` collation pinned; Hibernate `ddl-auto: validate`) |
| Default profile refuses to start without a signing secret (D9) | `java -jar build/libs/conduit-0.1.0.jar` with `CONDUIT_SECRET_KEY_BASE` unset | startup fails: "No signing secret configured ... CONDUIT_SECRET_KEY_BASE" |
| Default profile boots with a secret | `CONDUIT_SECRET_KEY_BASE=... java -jar build/libs/conduit-0.1.0.jar` | started on port 8080 against `jdbc:postgresql://localhost:5432/conduit`, V1 migration applied, no demo users seeded |

Red before green: every rule group's tests were run and seen to fail before implementation.
Groups 15, 16, 18, 19 and 23 were first red by compilation (the API under test did not exist yet);
the others were red by assertion. Exception: RULE-085 (`OptionalProfileFieldsTest`) was green on its
first run, because the rule is the absence of a constraint and the nullable `image`/`bio` columns from
task 1.2 already satisfied it; no code was needed for 20.2. Similarly the row-insert half of
`FollowRelationshipTest.userFollowsAnotherUser` was satisfied by the 1.2 mapping; group 14 was red on
the index check (`bothFollowerColumnsAreIndexed`).

## Deviations and substitutions

- **Testcontainers replaced by the local PostgreSQL 16** (no Docker daemon here). Tests use the `test`
  profile (`src/test/resources/application-test.yml`): `jdbc:postgresql://localhost:5432/conduit_test`,
  user `conduit`. Each test application context runs Flyway `clean` + `migrate`
  (`io.conduit.support.TestDatabaseConfig`, `spring.flyway.clean-disabled=false` in the test profile
  only), and every integration test truncates all seven tables first (`PostgresIntegrationTest`).
- **CI not executed in this environment.** `.github/workflows/ci.yml` runs `./gradlew build` with a
  `postgres:16` service (UTF8, `C.UTF-8`, database `conduit_test`); its first run is still to happen.
- **Parity harness deferred.** The "run the parity harness" step of every group (x.3) was not run and
  nothing under `.derive-spec/` was edited; adapters and the harness are handled in a central pass.
  The x.3 tasks were ticked once the tests were green and the ledger rows recorded.
- **Id and foreign-key types are `bigint`/`bigserial`** where the SQLite-dumped `db/schema.rb` says
  `integer`. Names and nullability are exactly the legacy ones.
- **Foreign-key constraint names** are `fk_articles_user_id`, `fk_comments_article_id`,
  `fk_comments_user_id` (Rails generates `fk_rails_<hash>`). Index names are the legacy ones.
- **Malformed `articles_tags` index not carried over** (design D5); no replacement index added.
- **Signing secret fails fast when blank** (design D9) instead of signing with an empty key.
  The default profile reads it only from `CONDUIT_SECRET_KEY_BASE`; the dev and test profiles provide
  non-production values.
- **Task order:** group 19 (password digest) was implemented just before group 18 (seed), because the
  seed tests assert the shared demo password through the digest.

## Legacy behavior preserved beyond the task text (checked against the running legacy app)

- The password is required on **every** save, not only on registration: a loaded user updated without
  re-supplying the password is rejected (legacy `PUT /api/user {"bio":"hi"}` returns
  `{"password":["can't be blank"]}`). Design's Risks section suggested registration-only; the legacy
  behavior was kept, pending the open SME question.
- `has_secure_password` caps the password at 72 characters (legacy returns
  `"is too long (maximum is 72 characters)"`); kept. Digests are `$2a$` bcrypt at cost 12 (cost 4 in
  the test profile, as Rails uses the minimum cost in tests); only the first 72 bytes count, as in bcrypt-ruby.
- Uniqueness checks are case-sensitive (legacy accepted `UPDPROBE9` next to `updprobe9`).
- Error messages and attribute order follow ActiveModel (`can't be blank`, `has already been taken`,
  `doesn't match Password`, `must exist`; user errors keyed password, username, email).
- `belongs_to` presence (`must exist`) is applied for Article.user and Comment.user/article.

## Open

- Design Open Questions (password on update, uniqueness on update, duplicate follows/tags/favourites,
  slug uniqueness) remain for an SME.
- Slug generation (`before_save :generate_slug`) is not part of this change; `articles.slug` stays unset
  until the article-authoring change.
- Spring Security's default response headers (e.g. `X-Frame-Options: DENY`, cache headers) differ from
  the legacy Rails defaults; the routing/surface change should align them.

## Parity (added 2026-11-16, after the HTTP API existed)

`scripts/parity.sh openspec/changes/derive-ruby-on-rails-realworld-example-app-setup`: 18 keys
`same`, 0 failed, no port fix needed. Acts: `.derive-spec/parity/adapters/acts_ruby_on_rails_realworld_example_app_setup.py`.
Model validations are driven through the endpoints that save the models; schema rules are observed
through the rows each act leaves (compared after every act) and through the 500 a database
rejection produces:

- RULE-011 / RULE-019: an update to another user's email / username skips the create-only
  validation and hits the unique index -> 500 on both; case variants are distinct values (201/200).
- RULE-021: destroying an article that still has comments -> 500 (foreign key, no cascade); after
  its comment is deleted the destroy is 204.
- RULE-022 / RULE-039: `tagList: ["x","x"]` writes two identical articles_tags rows (no unique
  index); favorite/follow twice write one row (the model guards with `include?`).
- RULE-015: an update may take another article's title (duplicate titles and slugs).

No action (not HTTP-observable): RULE-045 (seeds are not loaded; both databases are emptied before
every scenario), RULE-047 (signing secret source; each side signs with its own secret),
RULE-057 (API-only middleware: nothing in status or body), RULE-072 (framework defaults).
