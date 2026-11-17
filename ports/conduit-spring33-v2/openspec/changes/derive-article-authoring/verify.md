# Verify — derive-article-authoring

## Build

`./gradlew clean build`: BUILD SUCCESSFUL, 190 tests green (core 74, persistence 50, api 66). Per-row commands are in tests/test-plan.md.

## What was built

- core `service/ArticleService` (create, get, update, delete, batched `details`), `service/Slugs` (RULE-001), records `ArticleDraft`, `ArticleChanges`, `ArticleDetails`; `model/Owned` (the single RULE-012 check, implemented by Article and Comment); errors `NotOwnerException`, `UnsupportedArticleInputException`; ports `ArticleRepository` (save, findFirstBySlug, existsByTitle, delete, countFavorites, favoritedBy) and `TagRepository` (findByName, save).
- persistence `ArticleRepositoryAdapter` / `ArticleJpaRepository` (`@EntityGraph` author fetch on the slug lookup, one aggregate query for favorite counts, one for the viewer's favorites), `TagRepositoryAdapter`; `hibernate.default_batch_fetch_size=100` so authors and tag collections of many articles load in batches. `ArticleDetailsQueryCountTest` proves 6 articles render in at most 5 statements.
- api `ArticlesController` (POST /api/articles 200, GET/PUT /api/articles/:slug 200, DELETE 204), `request/WriteArticleRequest(@NotNull @Valid ArticleParams article)`, `response/ArticleView`, `SingleArticleResponse`, and `ArticleAssembler` (pure mapping from `ArticleDetails`). Every route needs a token.

## Parity (`scripts/parity.sh openspec/changes/derive-article-authoring`)

| Key | Verdict |
|---|---|
| RULE-001, 004, 012, 013, 014, 019, 021, 028 | same |
| RULE-057 | meets (the unknown-slug 500 bodies differ; status-only by checks.py) |
| RULE-056 | failed (deferred): the act's last step is `GET /api/articles?author=` — the article list belongs to `derive-article-discovery`. The storage part (two same-slug articles both stored, both created 200 with the same slug) matches; proven by ArticleRepositoryAdapterTest. |

## Legacy edge cases probed and matched

| Request | Legacy | Port |
|---|---|---|
| create without `tagList` (or `"tagList": null`) | 500, article row stored | 500, article row stored |
| create with blank fields | 422 bare map `{"title":["can't be blank"],...}` | same |
| create duplicate title | 422 `{"title":["has already been taken"]}` | same |
| `{}` or `{"article":{}}` | 400 | 400 |
| update with `tagList` | 500, unchanged | 500, unchanged |
| show/update/delete unknown slug | 500 | 500 |
| non-owner update/delete | 401 `{"errors":"Unauthorized"}` | same |
| show without token | 401 | 401 |
| `tagList: ["x","y","x"]` | tags x,y; links x,y,x; tagList `["x","y","x"]` | same |

## Contract vs mechanism — where the design bends

- 500 for an unknown slug and for tagList misuse: domain exceptions (`NotFoundException`, `UnsupportedArticleInputException`) mapped to a generic 500 in `ApiExceptionHandler`, keeping the legacy status without imitating its nil errors.
- Create without tagList keeps the stored article: `@Transactional(dontRollbackOn = UnsupportedArticleInputException.class)` on `ArticleService.create`, the smallest construct that keeps legacy's stored rows. Flagged for the SME; once answered this becomes a 422 or an empty list.
- 422 is the bare field map on these routes (legacy renders `@article.errors`): a controller-local `@ExceptionHandler`, as for PUT /api/user.
- An empty `article` object is refused with an `@AssertTrue` on `ArticleParams` (400), not strong-params emulation. `{"article":{"foo":1}}` is also 400 here, where legacy would go on (to 422 on create, 200 on update): not covered by any act.
- Bean validation runs before the handler, so a malformed body answers 400 before the ownership (401) and slug (500) checks that legacy makes first.
- A shared slug resolves to the lowest id (`findFirstBySlugOrderByIdAsc`), legacy's observable choice.
- An explicit `null` field in an update leaves the field unchanged (records cannot tell absent from null); legacy would fail with 422.
- Timestamps render as UTC ISO-8601 with milliseconds (`@JsonFormat`), the legacy format.

## Parity re-run after derive-article-discovery, -favorites and -comments (2026-11-17)

`scripts/parity.sh` was re-run on this change with the list, feed, favorite and comment routes in place. RULE-056: `same` (the act's closing `GET /api/articles?author=` now lists both same-slug articles as legacy does). Every other key is unchanged: `same`, RULE-057 `meets`. PATCH /api/articles/:slug is now routed to update as well (legacy's resources route accepts it; it answered 404 before).
