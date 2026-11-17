# Verification — derive-ruby-on-rails-realworld-example-app-setup

## Harness run

Legacy check, per key, before implementation:
`python .derive-spec/parity/harness.py openspec/changes/derive-ruby-on-rails-realworld-example-app-setup --scenario <KEY> --legacy-only | ds2 acts record --stdin .`
The run used `DS2_PARITY_LEGACY_URL=http://localhost:3000` and the legacy SQLite DB. All 12 keys with drafted acts gave `legacy holds` and were recorded (12 recorded, 0 rejected). A run over the whole change stops with exit 2 at RULE-013, because hand keys have no act, so the check ran one key at a time.

Port run: the port was started on :8083 with
`java -jar server/api/build/libs/conduit-api.jar --spring.profiles.active=dev` (database `conduit_v3`). Then:
`scripts/parity.sh openspec/changes/derive-ruby-on-rails-realworld-example-app-setup`
This runs the harness for each key and pipes the output to `ds2 parity record --stdin .`. It exited 1 (worst harness exit).

- Recorded verdicts: 12, all `failed`. Rejected: 0.
- No action, so not HTTP-observable: RULE-013, RULE-026, RULE-044. These keys are proven by tests (see below).

| Key | Verdict | Why |
|---|---|---|
| RULE-006 | failed | `POST /api/users` gives 404 on the port. Registration belongs to derive-user-accounts-and-profiles. |
| RULE-014 | failed | Same: `POST /api/users`. |
| RULE-029 | failed | `POST /api/users` and `POST /api/auth/login`. Login belongs to derive-authentication-and-session-tokens. |
| RULE-009, RULE-010, RULE-015, RULE-002 | failed | Login fails, then `POST/PUT /api/articles` is needed (derive-article-publishing-and-access-control). |
| RULE-012, RULE-017 | failed | Login, then article create, then `GET /api/tags` (derive-tags). |
| RULE-023 | failed | Login, then article create, then `POST/DELETE /api/articles/:slug/favorite` (derive-article-favorites). |
| RULE-024 | failed | Login, then `POST/DELETE /api/profiles/:username/follow` (derive-follow-relationships-and-profiles). |
| RULE-025 | failed | Login, then article create, then `POST /api/articles/:slug/comments` (derive-article-comments). |

Every failure has the same cause: the act's first request needs an endpoint that a later change owns. Under the brief, those endpoints are not implemented here. The 404s themselves match legacy behavior for an unrouted path. The storage side of every key is proven by the tests in `tests/test-plan.md`: the domain service, the 422 mapping and the stored rows in PostgreSQL. These keys should be re-run once the owning changes land. No act override was needed. No harness or adapter file was edited.

## Parity status

`ds2 parity status . --json`, entry for this change:

```
{"missing": ["RULE-013", "RULE-026", "RULE-044"], "stale": [],
 "tests": {"rows": 24, "proven": 24, "red": 0, "unproven": 0, "orphaned": 0,
           "keysWithoutRows": [], "open": 0},
 "closed": false}
```

- RULE-013 is proven by `OwnershipConstraintsTest`: FK and NOT NULL rejections, and no FKs on the join tables.
- RULE-026 is proven by `DemoSeedRunnerTest` and `DemoSeedIntegrationTest`. The seed is idempotent and runs only in dev and test.
- RULE-044 is proven by `BaseEntityTest`: a `@MappedSuperclass` with audit timestamps and no table of its own.

## Test suite

```
psql .../conduit_v3_test -c 'DROP SCHEMA public CASCADE; CREATE SCHEMA public;'
./gradlew clean build
```

The build ran against a fresh database. Result: BUILD SUCCESSFUL, 86 tests, 0 failures, 0 errors, 0 skipped. The build includes spotless (google-java-format), checkstyle, `-Xlint:all -Werror`, Flyway V1 and Hibernate `validate`. Each test-plan row's proof command was run with `--rerun` and passed.

`./gradlew :module:core:dependencies --configuration runtimeClasspath` shows no spring-web, spring-security or spring-context. The core module depends only on jakarta.persistence-api, jakarta.transaction-api and spring-data-commons (for the auditing annotations).

CI: `.github/workflows/ci.yml` runs build plus smoke against a PostgreSQL service, and an opt-in parity job (`workflow_dispatch`, which needs a reachable legacy app). The workflow cannot be run from this environment. "Runs green on a branch" (task 1.5) is therefore unverified. Its smoke command, `./gradlew :server:api:test --tests '*Smoke*'`, passes locally.

## Findings

Choices made to keep the contract, or where the tasks were bent:

- **Unknown route gives 404, not 401.** The security chain denies by default. Its `AuthenticationEntryPoint` asks the MVC `RequestMappingHandlerMapping` whether the path and method match a controller route (`RouteLookup`). If they do not, it answers 404, as the legacy router does. The advice also maps an unsupported method on a known path to 404, because legacy gives 404 for `DELETE /api/tags`. `spring.web.resources.add-mappings=false` keeps unknown paths from matching a static-resource handler.
- **Plain password is never on the entity (task 5.2).** The task asks for a `@Transient` password on `User`. Instead, the password lives only in the `NewUser` command record, which `UserService` validates and digests. The observable rule is identical, and plaintext never reaches a managed entity.
- **Core module dependencies.** Core depends on `spring-data-commons`, for `@CreatedDate` and `@LastModifiedDate`, and on `jakarta.transaction-api`, for `@Transactional` on services. The architecture table says "Jakarta Persistence API only". The Spring Data `AuditingEntityListener` is registered in persistence's `META-INF/orm.xml`, so core has no spring-data-jpa dependency. Domain services are plain classes, registered as beans in `DomainServicesConfiguration`.
- **Column types.** Ids are `bigint` identities and FK columns are `bigint`; legacy uses `integer`. `string` maps to `varchar` with no length, `text` to `text`, and `datetime` to `timestamp(6)` holding UTC. Names, nullability, unique indexes and FKs mirror `db/schema.rb`.
- **articles_tags index.** Legacy declares `index_articles_tags_on_:article_id,_and_:tag_id` on a malformed string-literal expression. V1 creates `index_articles_tags_on_article_id_and_tag_id` on `(article_id, tag_id)`, which is non-unique. Row parity is unaffected.
- **Tags as a list.** Tags are a `List` (bag) on `Article`, so a name given twice in one tagList is attached twice, as in legacy.
- **Missing tagList (RULE-015 case `missing_taglist`).** Legacy saves the article and then answers 500. Under D4 the port validates first: a blank field gives 422, as in legacy. It then rejects a null tagList with `IllegalArgumentException`, which maps to 500, and the transaction rolls back. Status matches legacy, but the port stores no article row. This is an open question (D4 pending SME). It will show as a stored-row difference on that case once the articles endpoint exists.
- **Signing secret.** `ConduitProperties` (`conduit.*`) refuses a missing or blank secret, or one under 32 bytes, so startup fails. The default profile has no secret and needs `CONDUIT_JWT_SECRET`. The dev and test profiles carry their own secrets. The secret is only bound and validated here. `JwtEncoder` and `JwtDecoder` belong to derive-authentication-and-session-tokens.
- **422 body shape.** The advice renders `ValidationException` as a top-level field-to-messages map, which is the legacy shape for articles and comments. Legacy registration wraps the map in `{"errors": ...}`. derive-user-accounts-and-profiles must add that envelope for `POST /api/users`.

Task 17.1 stays unticked. The harness cannot report "no status-code differences" until the later changes add the endpoints the acts call.

DECISION: FAIL

## Re-run after derive-authentication-and-session-tokens and derive-user-accounts-and-profiles

`scripts/parity.sh openspec/changes/derive-ruby-on-rails-realworld-example-app-setup` ran against the port on :8083 (default profile, secret from the environment). Its worst exit was 1.

| Key | Verdict | Now blocked by |
|---|---|---|
| RULE-006, RULE-014, RULE-029 | meets | none (registration and login now exist) |
| RULE-002, RULE-009, RULE-010, RULE-015 | failed | `POST/PUT /api/articles` gives 404 (derive-article-publishing-and-access-control) |
| RULE-012, RULE-017 | failed | the article endpoints, then `GET /api/tags` (derive-tags) |
| RULE-023 | failed | article create, then favorite (derive-article-favorites) |
| RULE-024 | failed | `POST/DELETE /api/profiles/:username/follow` (derive-follow-relationships-and-profiles) |
| RULE-025 | failed | article create, then comments (derive-article-comments) |

Login now succeeds in every act. Each remaining failure is the first request to an endpoint that a later change owns.
