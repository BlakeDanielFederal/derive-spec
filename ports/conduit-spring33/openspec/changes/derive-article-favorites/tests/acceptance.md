<!-- exported by ds2 handoff from run run-20261116-035827 at 2026-11-16T04:24:14+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-article-favorites

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-026 — Favorite / unfavorite article

Given: Article by slug
When: Favorite or unfavorite called
Then: Model favorite/unfavorite is invoked for the current user and article returned

Edge cases: Idempotency lives in the model
Citation: `app/controllers/articles_controller.rb:57-67`
Anchor: ArticlesController.favorite/unfavorite

## RULE-031 — Favorite an article (idempotent)

Given: A user and an article
When: The user favorites the article
Then: The user is added to the article's favoriting users unless already included

Edge cases: Duplicate favorite is ignored
Citation: `app/models/article.rb:24-26`
Anchor: Article#favorite

## RULE-032 — Unfavorite an article

Given: A user and an article
When: The user unfavorites the article
Then: The user is removed from the article's favoriting users

Edge cases: Deleting a user who is not in the list is a no-op
Citation: `app/models/article.rb:28-30`
Anchor: Article#unfavorite

## RULE-036 — Article favorite/unfavorite toggling

Given: An article slug
When: POST or DELETE /api/articles/:slug/favorite is called
Then: articles#favorite or articles#unfavorite runs, creating or retiring the favorite

Edge cases: These routes are declared before the articles resource, so they take precedence
Citation: `config/routes.rb:11-12`
Anchor: Rails.application.routes.draw
