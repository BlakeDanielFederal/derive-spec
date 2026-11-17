<!-- exported by ds2 handoff from run run-20261117-133415 at 2026-11-17T13:58:37+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-tags

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-042 — Tag list is public

Given: Any request
When: GET tags
Then: Returns the names of all tags

Edge cases: Skips authorize_request
Citation: `app/controllers/tags_controller.rb:2-6`
Anchor: TagsController

## RULE-046 — Article-tag association has a malformed index

Given: A join row is inserted
When: The index is evaluated
Then: It does not index or constrain article_id or tag_id

Edge cases: Duplicate article-tag pairs are not prevented.
Citation: `db/schema.rb:26-30`
Anchor: create_table articles_tags
