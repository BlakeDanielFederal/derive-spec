# Verify — derive-article-favorites

## Build

`./gradlew clean build`: BUILD SUCCESSFUL, 244 tests green. Per-row commands are in tests/test-plan.md.

## What was built

- core: `ArticleService.favorite(slug, user)` (adds only when the user has not favorited it: RULE-029) and `unfavorite` (removes every link of the pair; a no-op otherwise: RULE-030), both answering the article as the acting user sees it (RULE-022); ports `ArticleRepository.addFavorite/removeFavorite`.
- persistence: the adapter adds/removes through `Article.favoritedBy` (the `articles_users` mapping) and flushes; no new query shapes.
- api: `FavoritesController` (`POST`/`DELETE /api/articles/{slug}/favorite`, 200 `{"article": ...}`), token required; unknown slug 500 via the existing `NotFoundException` mapping.

## Parity (`scripts/parity.sh openspec/changes/derive-article-favorites`)

| Key | Verdict |
|---|---|
| RULE-002, 022, 029, 030, 034 | same |

Also closes `derive-ruby-on-rails-realworld-example-app-setup` RULE-038 (`same`).

## Legacy probes matched

POST twice keeps one favorite (count unchanged); DELETE twice and DELETE by a non-favoriter answer 200 with the count unchanged; unknown slug 500; no token 401; `GET .../favorite` 404; the show of a favorited article reports `favorited: true` only for the favoriter.

## Contract vs mechanism

No bends. Uniqueness of `(article_id, user_id)` stays a service rule, as in legacy's schema (no unique index; design 0.3).
