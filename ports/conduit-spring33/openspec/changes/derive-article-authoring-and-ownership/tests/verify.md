# Verify — derive-article-authoring-and-ownership

Date: 2026-11-16. Stack: Java 21, Spring Boot 3.3.13, local PostgreSQL 16 (`conduit_test`).

## What was built

| Endpoint / piece | Class | Legacy |
|---|---|---|
| POST /api/articles: **200** `{"article":{...}}`; 422 bare errors; 400 missing `article` | `io.conduit.article.ArticlesController#create` | `ArticlesController#create` |
| GET /api/articles/:slug (token required) | `ArticlesController#show` | `ArticlesController#show` |
| PUT and PATCH /api/articles/:slug: owner only (401 `{"errors":"Unauthorized"}` otherwise) | `ArticlesController#update` | `ArticlesController#update` |
| DELETE /api/articles/:slug: owner only, 204 no body, hard delete | `ArticlesController#destroy`, `ArticleService#destroy` | `ArticlesController#destroy` |
| `require(:article).permit(:title, :description, :body, tagList: [])` + params wrapper | `io.conduit.article.ArticleParams` on `io.conduit.common.StrongParams` (now shared with `UserParams`) | strong parameters |
| Slug = `title.parameterize` on every save | `io.conduit.article.Parameterize`, `ArticleService#save` | `Article#generate_slug` |
| Tag sync: find-or-create, append, no de-duplication | `ArticleService#syncTags` | `Article#sync_tags` |
| Owner check | `io.conduit.auth.Ownership#owner` over `io.conduit.common.OwnedRecord` (Article implements it) | `ApplicationController#owner?` |
| Article JSON for a viewer (the one renderer; reuse it for index/feed/favorite) | `io.conduit.article.ArticleJson` | `Article#as_json({}, current_user)` |
| Rails timestamp JSON (`...T..:..:..sssZ`) | `io.conduit.common.RailsTime` | ActiveSupport JSON |

## Commands

| Check | Command | Result |
|---|---|---|
| Each test-plan row (16) | the per-test command in its Proof column | passed |
| Full build | `./gradlew build` | BUILD SUCCESSFUL, 126 tests, 0 failures |
| Parity | `scripts/parity.sh openspec/changes/derive-article-authoring-and-ownership` | all 10 keys `same` |
| Regression parity | same script for user-account-management, authentication-and-token-security, profiles-and-following | all `same` |

Red before green: the tests ran red against stubs (`Parameterize` returning null, `Ownership` throwing,
no controller: 404s), then green. Acts: `.derive-spec/parity/adapters/acts_article_authoring_and_ownership.py`;
every key is HTTP-observable (RULE-043/044/067 through responses plus the compared database state).

## Legacy behaviors kept (checked against the running legacy app)

- Create answers 200, not 201. Without a permitted `tagList` (missing, or not an array of scalars) the
  article is **saved** and the request then fails with 500 (`sync_tags(nil)`); the params wrapper wraps
  top-level title/description/body (but never `tagList`), so such a body also saves and 500s.
- `tagList` values: nulls dropped (deep_munge), numbers/booleans cast (`5` -> "5", `true` -> "t"); a
  repeated name is attached twice and `tagList` shows it twice (no include? guard; open question kept).
- Unknown slug: show, update and destroy answer 500 (RULE-013 open question kept; tests assert only that
  the request fails without an article). Duplicate slugs: lookup takes the lowest id.
- Non-owner update/delete: 401 `{"errors":"Unauthorized"}` (not 403). The ownership check runs before
  the params are read, so a non-owner never gets a 400.
- Update with `tagList` raises UnknownAttributeError (500), nothing changes. Title uniqueness is checked
  on create only, so a rename can duplicate a title and slug. A symbols-only title gives slug "".
- Update reply key order: the attributes written in the request (permit order title, description, body),
  then slug, then the rest in column order (Rails materializes written attributes first).
- Delete of an article with comments fails on the comments foreign key (500), as legacy.

## Deviations and notes

- **GET /api/articles without a token**: index belongs to article discovery (RULE-051), so it is not
  added here; the authentication change's deferred parity check still waits for it. Show, update,
  delete and create without a token are checked (401) here.
- 400/500 bodies are Spring's error JSON, not Rails' debug page; parity compares their status only.
- `UserParams` now delegates `require`/cast to `StrongParams`; its non-object 500 is a
  `LegacyServerError` instead of an `IllegalArgumentException` (same 500 over HTTP).
- Tasks 5.2/9.2/10.2 (schema) needed no change: the setup change's schema already has the non-unique
  slug index, nullable text columns, no state fields and NOT NULL timestamps; the tests check them.
- Tasks name `python .derive-spec/parity/harness.py`; `scripts/parity.sh` (same harness) was used.
- Found outside this change: legacy GET /api/tags lists names in **alphabetical** order (SQLite reads
  the unique name index), the port lists them in id order. Left to article discovery (RULE-069).
