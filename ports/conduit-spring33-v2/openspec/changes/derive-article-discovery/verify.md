# Verify — derive-article-discovery

## Build

`./gradlew clean build`: BUILD SUCCESSFUL, 244 tests green (core 93, persistence 62, api 89). Per-row commands are in tests/test-plan.md.

## What was built

- core: `repository/ArticleFilter` (tag, author, favorited; null = not applied), `repository/OffsetLimit`; `ArticleRepository.findAll(filter, page)` and `findByAuthorFollowing(userId)`; `ArticleService.list(filter, offset, limit)` (paging only when both are given, limit 0 = empty) and `feed(user)`. Both render through the existing batched `details(list, viewer)` with no viewer, as legacy renders lists.
- persistence: `spec/ArticleSpecifications` (tag and favorited as `IN` membership subqueries, author as an equality on the author join, feed as an `IN` subquery over `followers`), `spec/OffsetPageRequest` (a `Pageable` by offset/limit), `ArticleJpaRepository.findAll(Specification, Sort|Pageable)` overridden with `@EntityGraph("author")`; sort `created_at DESC, id DESC`.
- api: `GET /api/articles` (and root `/articles`) with `@Valid @ModelAttribute ArticleListParams` (record; blank = absent; `@PositiveOrZero` offset/limit), `GET /api/articles/feed`, `MultipleArticlesResponse(articles, articlesCount)`, `ArticleAssembler.multiple`; root `/tags` (public), `/articles/:id` (no slug: 500), PATCH on `/api/articles/:slug`.
- No N+1: `ArticleDetailsQueryCountTest` now also proves the filtered paged list (<= 4 statements: page with authors, Pageable count, batched tags, favorite counts), the unpaged list and the feed (<= 3 each) and the comment list (<= 2), for six articles by six authors.

## Parity (`scripts/parity.sh openspec/changes/derive-article-discovery`)

| Key | Verdict |
|---|---|
| RULE-044, 045, 052, 058, 060 | same |
| RULE-051 | meets (the PUT-on-comment 404 bodies differ; status only) |

The ds2 status shows W_LEGACY_CONTRADICTS for RULE-044 from the legacy check: the drafted act also expects `feed_a` (a follows b) to show b's article, which legacy does not do. The port matches legacy on both feeds (`same`).

## Legacy probes matched

| Request | Legacy | Port |
|---|---|---|
| no params / one of offset, limit | all, newest first, count = all | same |
| offset=1&limit=2 | that page, count = 2 | same |
| offset=1&limit=10 past the end, limit=0 | `[]`, 0 | same |
| tag / author / favorited, exact and case-sensitive | exact matches | same |
| blank values (`author=`) | ignored | ignored |
| no token | 401 | 401 |
| feed with offset/limit | ignored | ignored |
| feed | articles by users who follow me | same |
| GET /tags without token | 200 tags | same |
| GET/PUT/DELETE /articles/1 | 401 / 500 | 401 / 500 |
| POST/PUT/DELETE /api/tags... | 404 | 404 |

## Contract vs mechanism — where it bends

- Odd paging values: legacy uses Ruby `to_i` (offset `abc` = 0, `2abc` = 2, `1.5` = 1) and SQLite semantics (negative offset = 0, negative limit = no limit, non-numeric limit = 500). Not reproduced (no Ruby number parsing): non-integer or negative offset/limit is a 400 from bean validation/binding. No act covers these.
- Duplicate rows: legacy repeats an article once per matching tag link (`["x","x"]` lists twice under `?tag=x`, count 2) unless an author filter switches ActiveRecord to a DISTINCT eager load, and `author`+`favorited` together apply both usernames to the author (table aliasing). Both are ActiveRecord SQL side effects (architecture s.1); the port lists each matching article once with the filters ANDed by meaning. No act covers these.
- `favorited` is false in every list and feed (legacy serializes the list without a current user); kept as contract.
- Root `/articles/:id` routes always answer the unknown-article 500 (a handler that raises `NotFoundException`), which is what legacy's slug actions do without a slug.
