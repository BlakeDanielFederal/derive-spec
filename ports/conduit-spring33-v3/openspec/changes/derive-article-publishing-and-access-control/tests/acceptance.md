<!-- exported by ds2 handoff from run run-20261117-133415 at 2026-11-17T13:58:37+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-article-publishing-and-access-control

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-011 — Articles have no required title, slug or body at the DB level

Given: An article is saved
When: Slug or title is null or duplicated
Then: The database accepts it

Edge cases: Slug is the public lookup key in routes (:slug), so duplicate slugs make lookups ambiguous.
Citation: `db/schema.rb:14-24`
Anchor: create_table articles

## RULE-027 — Only the owner can delete an article

Given: An authenticated user deletes an article
When: not the owner
Then: render_unauthorized

Edge cases: has_many :comments has no dependent option, and comments have a foreign key in some schemas, so deletion may fail or orphan comments; Join rows for tags and favorites are removed by HABTM
Citation: `app/controllers/articles_controller.rb:49-55`
Anchor: ArticlesController#destroy

## RULE-030 — Resource ownership check

Given: A model with user_id
When: owner? is called
Then: Returns true only if user_id matches the current user's id

Edge cases: 
Citation: `app/controllers/application_controller.rb:20-22`
Anchor: ApplicationController.owner?

## RULE-032 — Only the owner can update an article

Given: An authenticated user updates an article
When: owner?(article) is false
Then: render_unauthorized is returned

Edge cases: A missing article gives nil, so owner? and the update fail with a server error rather than a 404; article_params permits tagList, but update passes it directly to update and may raise
Citation: `app/controllers/articles_controller.rb:37-47`
Anchor: ArticlesController#update

## RULE-033 — Article listing, newest first, with filters

Given: A list request
When: params are present
Then: Order is created_at desc. offset/limit apply only if both are present. Filters apply for tag, author and favorited.

Edge cases: Offset or limit alone is ignored; The list is rendered with plain @articles, not as_json with the author, favorites or tags
Citation: `app/controllers/articles_controller.rb:4-13`
Anchor: ArticlesController#index

## RULE-034 — Article lookup by slug

Given: A slug param
When: one of those actions runs
Then: The first article with that slug is loaded

Edge cases: No not-found handling: unknown slugs leave @article nil, despite the bang name
Citation: `app/controllers/articles_controller.rb:71-73`
Anchor: ArticlesController#set_article!

## RULE-040 — Unscoped duplicate resource routes

Given: A client calls /comments, /tags or /articles
When: The path matches
Then: Full CRUD actions are routed to the controllers

Edge cases: These resources include update and destroy for tags and comments, which the API scope does not expose.
Citation: `config/routes.rb:2-4`
Anchor: Rails.application.routes.draw
