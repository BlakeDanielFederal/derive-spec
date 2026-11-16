# Verify — derive-article-discovery-and-presentation

Date: 2026-11-16. Stack: Java 21, Spring Boot 3.3.13, local PostgreSQL 16 (`conduit_test`, collation C.UTF-8).

## What was built

| Endpoint / piece | Class | Legacy |
|---|---|---|
| GET /api/articles[.:format] (token required, 401 without): tag / author / favorited filters, offset+limit only when both present | `io.conduit.article.ArticlesController#index`, `io.conduit.article.ArticleListing#index` | `ArticlesController#index`, `Article` scopes |
| GET /api/articles/feed[.:format]: articles of `@current_user.followers`, unpaged | `ArticlesController#feed`, `ArticleListing#feed` | `ArticlesController#feed` |
| `{articles: [...], articlesCount: n}`, each article rendered with no viewer | `io.conduit.article.ArticleJson#listed` (reuses `ArticleJson#of`) | `render_articles` |
| GET /api/tags[.:format]: names in byte order | `io.conduit.tag.TagsController`, `TagRepository#allNames` | `TagsController#index` (`Tag.pluck(:name)`) |
| Ruby `String#to_i` / `Kernel#Integer` casts for offset / limit | `io.conduit.common.RubyInteger` | ActiveModel integer type, `sanitize_limit` |

## Commands

| Check | Command | Result |
|---|---|---|
| Each test-plan row (19) | the per-test command in its Proof column | passed |
| Collation (task 2.4) | `./gradlew test --tests 'io.conduit.article.ArticleListingTest.filterCollationIsCaseSensitive'` | passed: C.UTF-8, byte-exact, case-sensitive |
| Full build | `./gradlew build` | BUILD SUCCESSFUL, 158 tests, 0 failures |
| Parity | `scripts/parity.sh openspec/changes/derive-article-discovery-and-presentation` | RULE-002, 050, 051, 055, 069 all `same` |

Red before green: the new tests were run against the source tree without this change
(`git stash -- src/main/java`): 15 of 16 failed (the collation test passed, as it reads the DB only).
Acts: `.derive-spec/parity/adapters/acts_article_discovery_and_presentation.py`. The RULE-051 act
also carries the deferred check of the authentication change: GET /api/articles without a token -> 401.

## Legacy behavior confirmed by probing and kept (keep-by-default; open questions unanswered)

- **articlesCount** is the size of the returned list: the page when paged (COUNT over the LIMIT
  subquery), the duplicated rows when a join duplicates an article, the distinct articles when eager-loaded.
- **favorited is always false in listings and the feed**: `render json: {articles: @articles}`
  serializes each article with `as_json(options)`, i.e. `current_user = nil`. Single-article
  responses (show, favorite) still pass the viewer.
- **Feed direction**: `@current_user.followers` = users who follow ME (followers.following_id = me).
  Kept as decided.
- **Duplicates**: an article linked twice to the same tag (`sync_tags` does not de-duplicate) is
  listed twice by `?tag=`; with `?author=` ActiveRecord eager-loads (`joins(:user)` + `includes(:user)`)
  and lists each article once, paging distinct ids.
- **author + favorited**: both scopes say `users.username`; with both joins present the plain
  `users` alias is the author, so the favorited value is compared with the author's username and the
  favoriters join only requires at least one favoriter (`author=x&favorited=y` with x != y is empty).
- **Paging casts**: offset via `to_i` ("abc" -> 0, "1.7" -> 1, negative -> no offset); limit via
  `Integer()` ("abc", "1.5", "2x", "08" -> 500; "010" -> 8, "0x1" -> 1; negative -> no limit, as
  SQLite). Blank values are not "present", so no paging. Repeated parameters: the last wins.
- **Ordering**: created_at desc; ties by id asc (SQLite's sort keeps the rowid scan order).
- **Tags** come in byte order (SQLite reads them from `index_tags_on_name`): uppercase before
  lowercase. The earlier `PublicEndpointsTest.tagListingWithoutToken` asserted id order and was
  corrected to the observed legacy order.

## Deviations

- None from tasks/design. Task wording "Run python .derive-spec/parity/harness.py" was carried out
  through `scripts/parity.sh` (the brief's wrapper around the same harness).
