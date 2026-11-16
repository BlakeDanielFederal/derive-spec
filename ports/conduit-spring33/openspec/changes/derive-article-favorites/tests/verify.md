# Verify — derive-article-favorites

Date: 2026-11-16. Stack: Java 21, Spring Boot 3.3.13, local PostgreSQL 16 (`conduit_test`).

## What was built

| Endpoint / piece | Class | Legacy |
|---|---|---|
| POST /api/articles/:slug/favorite[.:format]: 200 `{"article":{...}}` for the viewer | `io.conduit.article.ArticlesController#favorite` | `ArticlesController#favorite` |
| DELETE /api/articles/:slug/favorite[.:format]: 200 `{"article":{...}}` | `ArticlesController#unfavorite` | `ArticlesController#unfavorite` |
| Favorite unless already included (check, then insert) | `io.conduit.article.ArticleService#favorite`, `ArticleRepository#insertFavorite` | `Article#favorite` |
| Unfavorite: delete every articles_users row of the pair; no-op for a non-member | `ArticleService#unfavorite`, `ArticleRepository#deleteFavorite` | `Article#unfavorite` |
| favorited / favoritesCount in the article JSON | `io.conduit.article.ArticleJson` (existing) | `Article#as_json` |
| Rails has no 405: an unrouted verb on a routed path is 404 (GET/PUT .../favorite) | `io.conduit.config.RoutingErrors` | Rails routing |

## Commands

| Check | Command | Result |
|---|---|---|
| Each test-plan row (8) | the per-test command in its Proof column | passed |
| Full build | `./gradlew build` | BUILD SUCCESSFUL, 158 tests, 0 failures |
| Parity | `scripts/parity.sh openspec/changes/derive-article-favorites` | RULE-026, 031, 032, 036 all `same` |

Red before green: against the tree without this change the model tests did not compile
(`ArticleService#favorite/unfavorite` missing) and the HTTP tests answered 404. Acts:
`.derive-spec/parity/adapters/acts_article_favorites.py`.

## Legacy behavior kept

- A repeated favorite and an unfavorite without a prior favorite both answer 200 with the article
  (design open question RULE-036: the status is now confirmed as 200 by probing legacy).
- Unknown slug: `find_by_slug` returns nil and `nil.favorite` raises: 500 in both actions.
- No token: 401 `{"errors":"Unauthorized"}`. The `.json` format suffix is accepted.
- No storage-level uniqueness on articles_users (the read-then-write race is kept, as designed).

## Deviations

- `RoutingErrors` (405 -> 404) is global, not favorites-specific: legacy answers 404 for any verb
  that is not routed. No earlier test relied on a 405.
