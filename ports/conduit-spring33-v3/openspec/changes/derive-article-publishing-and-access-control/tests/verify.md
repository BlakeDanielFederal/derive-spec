# Verification — derive-article-publishing-and-access-control

## Harness run

The port ran on :8083 with the default profile and a random secret set only in its environment. `scripts/parity.sh openspec/changes/derive-article-publishing-and-access-control` gave a worst exit of 0, with every verdict recorded.

| Key | Verdict | Note |
|---|---|---|
| RULE-011 | meets | Renaming b to a's title gives the same slug `r014-original`, and two rows share it. |
| RULE-027 | meets | A non-owner delete gets 401 `{"errors":...}`; the owner's delete gets 204. |
| RULE-030 | meets | |
| RULE-032 | meets | |
| RULE-033 | meets | All four cases: no paging, both, offset only, limit only. |
| RULE-034 | meets | Uses the favorite endpoint, which this change implements (see below). |
| RULE-040 | meets | `GET /tags` is open; `DELETE /api/tags/1` gives 404. |

`ds2 parity status`: 16/16 test rows proven. The parity runs of setup, authentication and user accounts were repeated after this change. All meet except setup RULE-025 (comment create), which waits for the comments change.

## Test suite

`./gradlew build`: BUILD SUCCESSFUL, 220 tests, 0 failures. New:

- `ArticleAccessTest` (core): ownership, update, delete, slug lookup, list, feed, favorites and details.
- `ArticleQueriesTest` (PostgreSQL): filters, paging, feed, RULE-011 storage, the owner delete's join rows, the foreign-key refusal for a commented article, stored tag order, and a statement-count check for N+1.
- `TagNamesTest`.
- `ArticlesControllerTest` (MockMvc): every route, including the top-level ones.
- `ArticleFlowIntegrationTest` (`@SpringBootTest`, PostgreSQL).

The existing `ArticleServiceTest` and `DomainValidationHttpTest` were adapted to the new `update(user, slug, changes)` signature. Three `@ApiWebMvcTest` probes were scoped to one controller, so they need no article beans.

Test-first was not followed strictly. The tests were written right after the code, and not run red first.

## Legacy probes (curl on :3000) and how the port matches them

| Case | Legacy | Port |
|---|---|---|
| Create without `tagList` | 500, and the article row **is stored** without tags | The same. `ArticleService.create` is `@Transactional(dontRollbackOn = UnsupportedArticleInputException.class)`: it saves, then throws, and the commit keeps the row. |
| Create with `tagList: []` | 200 | 200 |
| Create with `{}` or `{"article":{}}` | 400 | 400 (`@NotNull @Valid` plus `@AssertTrue isGiven()`) |
| Update with `tagList` (owner) | 500, nothing changes | The same: the owner check runs, then `UnsupportedArticleInputException` before any change |
| Update with `tagList` (non-owner) | 401 | 401 (the owner check runs first) |
| Unknown slug: show, update, delete | 500 | 500 (`ArticleNotFoundException`) |
| Unknown slug without a token | 401 | 401 (security runs first) |
| Delete of an article with comments | 500, rolled back | 500: the comments foreign key refuses it, and the transaction rolls back |
| Delete OK | 204, no body; `articles_tags` and `articles_users` rows removed | The same (Hibernate clears the owned join tables) |
| Lists and feed | `favorited` is always `false` (rendered without the viewer); `articlesCount` = number of entries returned, after paging | The same: `ArticleAssembler.multiple` describes the page with no viewer, and `MultipleArticlesResponse.of` counts the entries |
| `tagList` order | Insertion order of `articles_tags` | Read without ORDER BY, in storage order (insertion order in practice) |
| `GET /api/tags`, `/tags` | Names in name order (SQLite answers from the unique name index) | `order by t.name` (the database collation is C, so byte order as in SQLite) |
| Top-level `/articles/{id}` (GET, PUT, PATCH, DELETE) | 401 without a token, else 500 (no slug param, so no article) | The same: the handler throws `ArticleNotFoundException` |
| Top-level `/comments` (GET, POST) and `DELETE /comments/{id}` | 401 without a token, else 404 | The same: `CommentsController` throws `ResponseStatusException(404)` |
| Other top-level `/tags/...` and `/comments/...` routes | 404 | 404 (no route) |

## Mechanism and contract choices

- **Domain.** `ArticleService` (core) holds the rules: slug lookup (`findFirstBySlugOrderByIdAsc`), the ownership predicate `Article.isOwnedBy(user)` (RULE-030; compares ids), owner-only update and delete (`NotOwnerException`, mapped to 401 `{"errors":"Unauthorized"}`), the tag-list rules, idempotent favorites, the list and the feed.
- **List.** `ArticleQuery(tag, author, favorited, offset, limit)` becomes Spring Data `Specification`s (`ArticleSpecifications`). They run with `Sort` by `createdAt` DESC, or with an `OffsetLimitRequest` `Pageable` only when both offset and limit are given. Blank filters count as absent, as `present?` does. No string-built SQL.
- **No N+1.** Every finder has `@EntityGraph(attributePaths = "author")`. `ArticleService.describe(page, viewer)` then runs one query each for tag names, favorite counts and the viewer's favorites, all `IN (:ids)`. `ArticleQueriesTest.detailsOfAPage_takeAFixedNumberOfQueries` checks the statement count with Hibernate statistics.
- **Rendering.** `ArticleAssembler` builds `SingleArticleResponse` / `MultipleArticlesResponse` from `ArticleView(title, slug, description, body, created_at, updated_at, author: UserView, favorited, favoritesCount, tagList)`. The `id` and `user_id` are never rendered.
- **Legacy 500s (bent to the contract).** Unknown slug, unknown username and the two tag-list cases are named domain exceptions. They map to 500 in one advice handler, documented as suspected defects pending the SME. Message text is ours.
- **Scope spill-over (needed by this change's acts).** The parity acts call the favorite endpoint (RULE-034) and `GET /tags` (RULE-040). So `FavoritesController` (POST/DELETE `/api/articles/{slug}/favorite`), `TagsController` (`/api/tags`, `/tags`, open) and the top-level `/comments` routes are implemented here. The favorites, tags and comments changes still own their own tasks and test rows.

## Not matched (edges outside every act)

- A tag listed twice on one article, filtered by that tag: legacy lists the article twice, while Hibernate 6 returns each root entity once.
- Update with `"title": null`: legacy sets null and answers 422, while the port treats null as "not given" and answers 200.
- Update by a non-owner, or of an unknown slug, with no `article` payload: legacy answers 401 / 500, because its owner check runs before the params check. The port answers 400 first, since the body is validated before the handler runs.
- Non-numeric `offset` / `limit`: legacy uses Ruby integer coercion; the port does not reproduce it.
