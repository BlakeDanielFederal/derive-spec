<!-- exported by ds2 handoff from run run-20261117-133415 at 2026-11-17T13:58:37+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-article-favorites

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-003 — Favorites count and favorited flag

Given: An article being rendered
When: as_json runs
Then: favoritesCount = users.count, favorited = users.include?(current_user), tagList = tag names, id and user_id are omitted

Edge cases: With no current user, favorited is false
Citation: `app/models/article.rb:32-39`
Anchor: Article#as_json

## RULE-018 — Favorite an article idempotently

Given: A current user and an article
When: favorite is called
Then: The user is added to the article's favoriting users unless already included

Edge cases: Any authenticated user can favorite, including the author
Citation: `app/models/article.rb:24-26`
Anchor: Article#favorite

## RULE-019 — Unfavorite an article

Given: An article
When: unfavorite is called
Then: The user is removed from the article's users

Edge cases: Unfavoriting an article never favorited is harmless
Citation: `app/models/article.rb:28-30`
Anchor: Article#unfavorite
