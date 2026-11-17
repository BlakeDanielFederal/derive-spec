# Verify — derive-ruby-on-rails-realworld-example-app-setup

## Build

- `./gradlew clean build` from a fresh `conduit_v2_test` schema (public schema dropped first): BUILD SUCCESSFUL.
  Flyway applied `V0__baseline` and `V1__legacy_schema`; Hibernate `ddl-auto=validate` passed; 59 tests green
  (core 9, persistence 38, api 12 – see tests/test-plan.md for the per-row commands).
- `./gradlew projects` lists `:module:core`, `:module:persistence`, `:server:api`.
- `./gradlew :module:core:dependencies --configuration runtimeClasspath`: jakarta.persistence-api,
  jakarta.transaction-api, spring-data-commons only (no Spring Web, no Security).
- Lint/format: Spotless (google-java-format 1.25.2) runs in `check`; javac `-Xlint:all -Werror`.

## Schema against legacy (task 16.2)

Compared the migrated `conduit_v2` schema with the legacy SQLite schema (columns in order, foreign keys,
index names and uniqueness) for all seven tables: identical, except the `articles_tags` index. Legacy's
`%i[:article_id, :tag_id]` produced a malformed expression index named
`index_articles_tags_on_:article_id,_and_:tag_id`; the port declares the evident intent, a plain non-unique
composite index `index_articles_tags_on_article_id_and_tag_id` (design D4). Column types: ids and reference
columns are `bigint` (identity primary keys), Rails `string` -> `character varying`, `text` -> `text`,
`datetime` -> `timestamp(6) without time zone` holding UTC.

## Parity

Port running on :8080 (`java -jar server/api/build/libs/conduit-api.jar --spring.profiles.active=dev`),
`scripts/parity.sh openspec/changes/derive-ruby-on-rails-realworld-example-app-setup`:

| Key | Verdict | Why |
|---|---|---|
| RULE-007, 008, 009, 043, 061 | failed (deferred) | Drafted acts call `POST /api/users`; registration belongs to `derive-user-accounts`. Port answers 401 (deny-by-default). |
| RULE-036 | failed (deferred) | Needs `POST /api/auth/login` (`derive-authentication-token-security`) and `POST /api/profiles/:u/follow` (`derive-profiles-following`). |
| RULE-037, 040 | failed (deferred) | Needs login and `POST/PUT /api/articles` (`derive-article-authoring`). |
| RULE-038 | failed (deferred) | Needs login, article create and `POST /api/articles/:slug/favorite` (`derive-article-favorites`). |
| RULE-010, 011, 017, 018, 041 | no action (not HTTP-observable) | Proven by tests: ArticleAuthorTest, ReferentialIntegrityTest, UniqueTagTest, CommentRequiresTest, SeedUsersTest + SeedProfileGateTest. |

The underlying storage rules of every deferred key are proven by the persistence/core tests in the test
plan. Re-run this change's parity once the Tier-2 endpoints exist; no port change is expected for the
storage part (the stored-row shapes are already the legacy ones).

## Notes on contract vs mechanism

- `module:core` depends on `spring-data-commons` for `@CreatedDate`/`@LastModifiedDate` only; the auditing
  listener is registered from `module:persistence` via `META-INF/orm.xml`, so core needs no Spring Data JPA.
- Core services carry `jakarta.transaction.Transactional` (honoured by Spring) and are wired as beans in
  `server:api` (`DomainConfig`), keeping core free of Spring stereotypes.
- The seed runner is idempotent (skips existing username/email), unlike `db:seed`; stored rows are the same
  on a first run (design D7). Its password comes from `conduit.seed.password` in `application-dev.yml` /
  test resources only.
- `conduit.secret` is validated at startup (`@NotBlank` + >= 32 bytes); the default profile fails to start
  without `CONDUIT_SECRET`.

## Not run here

- Task 1.4: `.github/workflows/ci.yml` (Gradle build with a PostgreSQL 16 service) is written but no CI
  run is possible in this environment.

## Parity re-run after derive-authentication-token-security and derive-user-accounts (2026-11-17)

Port on :8080 with the default profile (`CONDUIT_SECRET` from the environment),
`scripts/parity.sh openspec/changes/derive-ruby-on-rails-realworld-example-app-setup`:

| Key | Verdict | Note |
|---|---|---|
| RULE-007, 008, 009, 043, 061 | same | Registration and login now exist; tasks 2.3, 3.3, 4.3, 14.3, 15.3 ticked. |
| RULE-036 | failed (deferred) | `POST /api/profiles/:u/follow` answers 404 (`derive-profiles-following`). |
| RULE-037, 038, 040 | failed (deferred) | `POST /api/articles` answers 404 (`derive-article-authoring`, `derive-article-favorites`). |
| RULE-010, 011, 017, 018, 041 | no action | Unchanged: not HTTP-observable, proven by tests. |

## Parity re-run after derive-profiles-following and derive-article-authoring (2026-11-17)

| Key | Verdict |
|---|---|
| RULE-007, 008, 009, 036, 037, 040, 043, 061 | same |
| RULE-038 | failed (deferred): `POST /api/articles/:slug/favorite` answers 404 (`derive-article-favorites`). |

## Parity re-run after derive-article-discovery, -favorites and -comments (2026-11-17)

`scripts/parity.sh` was re-run on this change with the list, feed, favorite and comment routes in place. RULE-036, RULE-037, RULE-038, RULE-040: `same` (and RULE-007, 008, 009, 043, 061 `same`). The earlier 'deferred' rows above are superseded. RULE-010, 011, 017, 018, 041 still have no HTTP action and stay proven by their persistence/config tests.
