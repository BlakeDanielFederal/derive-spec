<!-- exported by ds2 handoff from run run-20261116-035827 at 2026-11-16T04:24:14+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-article-discovery-and-presentation

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-002 — Article representation with favorites and tags

Given: An article and an optional viewing user
When: The article is serialized
Then: id and user_id are omitted. author = the article's user. favorited = users.include?(current_user). favoritesCount = users.count. tagList = tag names.

Edge cases: With no current_user (nil), favorited is false
Citation: `app/models/article.rb:32-39`
Anchor: Article#as_json

## RULE-050 — Feed of followed users' articles

Given: Authenticated user
When: Feed requested
Then: Articles where author is in @current_user.followers

Edge cases: No pagination
Citation: `app/controllers/articles_controller.rb:15-19`
Anchor: ArticlesController.feed

## RULE-051 — Article listing newest first with optional filters

Given: Query params
When: offset AND limit both present
Then: Apply offset/limit; otherwise no paging (all articles)

Edge cases: articlesCount is computed from the already paged relation
Citation: `app/controllers/articles_controller.rb:4-13`
Anchor: ArticlesController.index

## RULE-055 — Article filters by tag, author, favoriter

Given: A filter value
When: The matching scope is applied
Then: Only articles with an exact match on tags.name, users.username (author) or users.username (favoriter) are returned

Edge cases: Exact, case-sensitive matching depends on the database collation
Citation: `app/models/article.rb:12-14`
Anchor: Article (scopes)

## RULE-069 — Tag listing

Given: Any request
When: Tags requested
Then: Array of all tag names

Edge cases: none
Citation: `app/controllers/tags_controller.rb:4-6`
Anchor: TagsController.index
