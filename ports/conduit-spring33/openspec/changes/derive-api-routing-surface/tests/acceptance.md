<!-- exported by ds2 handoff from run run-20261116-035827 at 2026-11-16T04:24:14+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-api-routing-surface

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-065 — Unprefixed duplicate resources (comments, tags, articles)

Given: A client calls /comments, /tags or /articles
When: The route matches
Then: The standard seven resource actions are routed to the controllers, including create, update and destroy for tags and comments

Edge cases: The articles resource is declared again under /api with param :slug, so the two routes identify articles differently
Citation: `config/routes.rb:2-4`
Anchor: Rails.application.routes.draw

## RULE-066 — Public API route surface for auth, users and profiles

Given: A client calls /api/*
When: The method and path match a declared route
Then: The request is dispatched to the named controller action (authentication#login, users#show/create/custom_update/current, articles#favorite/unfavorite/feed, comments index/create/destroy, profiles#show/follow/unfollow)

Edge cases: Unmatched routes fall through to Rails' default routing error (404); Authentication and authorization are not enforced in this file; they must be in the controllers, which were not read
Citation: `config/routes.rb:5-23`
Anchor: Rails.application.routes.draw
