<!-- exported by ds2 handoff from run run-20261116-035827 at 2026-11-16T04:24:14+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-article-authoring-and-ownership

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-001 — Slug derived from title on every save

Given: An article being saved (before_save callback)
When: The save happens, on create or update
Then: slug is set to title.parameterize (lowercased, URL-safe, hyphen-separated)

Edge cases: Renaming an article changes its slug, so old URLs stop resolving; A title made only of symbols could parameterize to an empty slug
Citation: `app/models/article.rb:43-45`
Anchor: Article#generate_slug

## RULE-005 — Only the author may edit an article

Given: An article found by slug
When: Current user is not owner
Then: 401 Unauthorized

Edge cases: tagList is passed to update un-excepted (article_params includes tagList), unlike create; tags are not synced on update
Citation: `app/controllers/articles_controller.rb:37-47`
Anchor: ArticlesController.update

## RULE-013 — Article lookup by slug without not-found handling

Given: Slug
When: No article matches
Then: @article is nil, causing NoMethodError (500)

Edge cases: none
Citation: `app/controllers/articles_controller.rb:71-73`
Anchor: ArticlesController.set_article!

## RULE-023 — Only the author may delete an article

Given: An article found by slug
When: Current user is owner
Then: Article is destroyed (hard delete)

Edge cases: Dependent cleanup of comments/favorites depends on model (not in scope)
Citation: `app/controllers/articles_controller.rb:49-55`
Anchor: ArticlesController.destroy

## RULE-025 — Article creation with tag sync

Given: Article params title, description, body, tagList
When: Save succeeds
Then: Tags are synchronized and the article is returned

Edge cases: Missing :article key raises ParameterMissing
Citation: `app/controllers/articles_controller.rb:25-35`
Anchor: ArticlesController.create

## RULE-030 — Tag sync by name with find-or-create

Given: A list of tag names
When: sync_tags is called
Then: Each name is found or created as a Tag and appended to the article's tags

Edge cases: Creates tags that don't exist yet
Citation: `app/models/article.rb:16-22`
Anchor: Article#sync_tags

## RULE-049 — Owner check helper

Given: A record with user_id
When: Ownership is checked
Then: True only if user_id equals current user id

Edge cases: none
Citation: `app/controllers/application_controller.rb:20-22`
Anchor: ApplicationController.owner?

## RULE-067 — Article slug lookup (non-unique)

Given: two articles with the same slug
When: they are saved
Then: the database accepts both

Edge cases: title, slug, description and body are all nullable.
Citation: `db/migrate/20230104113934_create_articles.rb:13-13`
Anchor: CreateArticles.change
Also cited: `db/schema.rb:22-22`

## RULE-043 — Schema defines no state or status fields

Given: the full schema
When: it is inspected
Then: there is no published, draft or soft-delete field, so deletion is a hard delete

Edge cases: Foreign keys prevent deleting parents that still have children.
Citation: `db/schema.rb:13-77`

## RULE-044 — Record timestamps

Given: a record is created or updated
When: it is saved
Then: created_at and updated_at must be present

Edge cases: Followers and the join tables have no timestamps.
Citation: `db/schema.rb:20-69`
Anchor: create_table articles / comments / tags / users
