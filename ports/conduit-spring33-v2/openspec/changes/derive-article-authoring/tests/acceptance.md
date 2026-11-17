<!-- exported by ds2 handoff from run run-20261117-023154 at 2026-11-17T02:58:21+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-article-authoring

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-001 — Slug derived from title

Given: An article is about to be saved (create or update)
When: before_save runs
Then: slug = title.parameterize (lowercase, non-alphanumerics replaced by hyphens)

Edge cases: none
Citation: `app/models/article.rb:43-45`
Anchor: Article#generate_slug

## RULE-004 — Only author may update article

Given: An existing article
When: A user updates it
Then: A non-owner gets 401 Unauthorized. An owner's update is saved and the article is returned. A failed validation returns 422 with the errors.

Edge cases: 
Citation: `app/controllers/articles_controller.rb:37-47`
Anchor: ArticlesController.update

## RULE-012 — Ownership check helper

Given: A model with a user_id
When: owner? is called
Then: It returns true only if model.user_id equals the current user's id.

Edge cases: 
Citation: `app/controllers/application_controller.rb:20-22`
Anchor: ApplicationController.owner?

## RULE-013 — Article required fields

Given: An article is being saved
When: title, description or body is blank
Then: Validation fails and the record is not saved (errors on the blank field)

Edge cases: none
Citation: `app/models/article.rb:4-4`
Anchor: Article

## RULE-014 — Article title unique on creation

Given: A new article
When: its title equals another article's title
Then: Create fails validation

Edge cases: Uniqueness is not re-checked on update, so a title can be changed to a duplicate.
Citation: `app/models/article.rb:5-5`
Anchor: Article

## RULE-019 — Only author may delete article

Given: An existing article
When: A user deletes it
Then: A non-owner gets 401. An owner's article is destroyed.

Edge cases: The action renders no explicit body, so Rails returns 204 for API controllers. Cascading deletion of comments depends on the model.
Citation: `app/controllers/articles_controller.rb:49-55`
Anchor: ArticlesController.destroy

## RULE-021 — Create article with tags

Given: An authenticated user and an article payload with title, description, body and tagList
When: They create an article
Then: The article is built under the current user. If it saves, tags are synced and the article is returned. If not, the response is 422 with the errors.

Edge cases: Tags are synced only after a successful save. The validation rules themselves are in the model, which is out of scope.
Citation: `app/controllers/articles_controller.rb:25-35`
Anchor: ArticlesController.create

## RULE-028 — Tag sync by find-or-create

Given: A list of tag names
When: sync_tags is called
Then: Each tag is found or created by name and appended to the article's tags

Edge cases: New tags are created on demand.
Citation: `app/models/article.rb:16-22`
Anchor: Article#sync_tags

## RULE-056 — Article slug lookup index (not unique)

Given: Two articles have the same slug
When: They are saved
Then: The database accepts both, because the slug index is non-unique

Edge cases: Title, slug, description and body are all nullable. No length limits apply except the database defaults.
Citation: `db/migrate/20230104113934_create_articles.rb:13-13`
Anchor: CreateArticles.change

## RULE-057 — Article lookup by slug

Given: A slug param
When: A single-article action runs
Then: The article is found by slug, or nil is returned.

Edge cases: 
Citation: `app/controllers/articles_controller.rb:71-73`
Anchor: ArticlesController.set_article!
