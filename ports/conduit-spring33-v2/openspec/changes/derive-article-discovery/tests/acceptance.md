<!-- exported by ds2 handoff from run run-20261117-023154 at 2026-11-17T02:58:21+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-article-discovery

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-044 — Feed of followed users' articles

Given: An authenticated user
When: They request the feed
Then: Articles whose author is in @current_user.followers are returned in created_at descending order.

Edge cases: Offset and limit are not applied to the feed.
Citation: `app/controllers/articles_controller.rb:15-19`
Anchor: ArticlesController.feed

## RULE-045 — Public article listing with filters and pagination

Given: A request to list articles
When: Filter or paging params are present
Then: Articles are ordered by created_at descending. Offset and limit are applied only when BOTH are present. Tag, author and favorited filters are applied when present. The response is {articles, articlesCount}.

Edge cases: If only offset or only limit is given, paging is ignored and all articles are returned. articlesCount is computed on the relation after offset and limit.
Citation: `app/controllers/articles_controller.rb:4-13`
Anchor: ArticlesController#index

## RULE-051 — Slug-keyed articles with nested comments and feed

Given: An article slug
When: Any request to /api/articles/:slug/comments or GET /api/articles/feed
Then: comments#index, create or destroy runs, or articles#feed runs

Edge cases: Comments can't be updated or shown individually. The feed route is a collection route, so it doesn't collide with :slug.
Citation: `config/routes.rb:14-17`
Anchor: scope :api

## RULE-052 — Public unscoped CRUD exposure for comments, tags, articles

Given: A request to a root-level path such as /articles, /tags or /comments
When: The router matches a standard REST verb and path
Then: The request is dispatched to the matching controller action, with no route-level restriction on actions

Edge cases: Articles are keyed by :id here. The /api version below is keyed by :slug.
Citation: `config/routes.rb:2-4`

## RULE-058 — Article filter scopes

Given: A filter value
When: the scope is applied
Then: The query joins the related table and matches the name or username exactly

Edge cases: none
Citation: `app/models/article.rb:12-14`
Anchor: Article scopes

## RULE-060 — Tag listing

Given: A client
When: GET /api/tags
Then: tags#index runs

Edge cases: 
Citation: `config/routes.rb:25-25`
Anchor: scope :api
