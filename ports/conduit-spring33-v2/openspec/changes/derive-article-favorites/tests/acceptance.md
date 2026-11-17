<!-- exported by ds2 handoff from run run-20261117-023154 at 2026-11-17T02:58:21+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-article-favorites

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-002 — Article JSON representation with favorites

Given: An article and an optional current user
When: it is serialized
Then: favorited = users.include?(current_user); favoritesCount = users.count; tagList = tag names; id and user_id are excluded

Edge cases: A nil current_user gives favorited false.
Citation: `app/models/article.rb:32-39`
Anchor: Article#as_json

## RULE-022 — Favorite and unfavorite article

Given: An authenticated user and an article
When: They favorite or unfavorite it
Then: The model records or removes the favorite, and the article is rendered from the current user's viewpoint.

Edge cases: Repeat favorites are handled in the model, which is out of scope.
Citation: `app/controllers/articles_controller.rb:57-67`
Anchor: ArticlesController.favorite/unfavorite

## RULE-029 — Favorite article idempotent

Given: A user and an article
When: the user favorites it
Then: The user is added to the article's users unless already there

Edge cases: Favoriting twice does nothing.
Citation: `app/models/article.rb:24-26`
Anchor: Article#favorite

## RULE-030 — Unfavorite article

Given: A user
When: the user unfavorites
Then: The user is removed from the article's users

Edge cases: Deleting a non-member does nothing.
Citation: `app/models/article.rb:28-30`
Anchor: Article#unfavorite

## RULE-034 — Article favorite and unfavorite

Given: An article slug
When: POST or DELETE /api/articles/:slug/favorite
Then: articles#favorite creates the favorite and articles#unfavorite retires it

Edge cases: These routes are declared before the articles resource.
Citation: `config/routes.rb:11-12`
Anchor: scope :api
