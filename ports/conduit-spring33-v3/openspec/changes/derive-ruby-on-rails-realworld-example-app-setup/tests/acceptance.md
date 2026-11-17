<!-- exported by ds2 handoff from run run-20261117-133415 at 2026-11-17T13:58:37+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-ruby-on-rails-realworld-example-app-setup

The implementation order is in `openspec/INDEX.md`. No dependencies.

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-006 — User required fields and uniqueness

Given: A user being saved
When: Username, email or password is blank, or on create the email or username already exists
Then: Save fails and errors are returned (422 from the controllers)

Edge cases: The database also has unique indexes on username and email (migration lines 13-14). Uniqueness is case-sensitive by default, and the model check runs only on create.
Citation: `app/models/user.rb:6-8`
Anchor: User
Also cited: `db/schema.rb:70-70`; `db/schema.rb:71-71`

## RULE-009 — Article requires title, description, body

Given: An article being created or updated
When: title, description or body is blank
Then: Save fails and the controller returns the errors with HTTP 422

Edge cases: Applies on create and update
Citation: `app/models/article.rb:4-4`
Anchor: Article

## RULE-010 — Article title unique on create

Given: A new article
When: its title equals another article's title
Then: Creation is rejected with 422 and errors

Edge cases: Uniqueness is only checked on create, so an update can rename an article to a duplicate title and the slug then collides
Citation: `app/models/article.rb:5-5`
Anchor: Article

## RULE-012 — Tag names are unique

Given: A tag exists
When: A duplicate name is inserted
Then: The database rejects it

Edge cases: Null names are allowed.
Citation: `db/schema.rb:59-59`
Anchor: create_table tags

## RULE-013 — Articles, comments and the users who own them are required and enforced

Given: An article or comment is created
When: Its user_id or article_id points to no row
Then: The database rejects the write (foreign key violation, NOT NULL on the id columns)

Edge cases: There are no foreign keys on articles_tags, articles_users or followers, so orphan rows are possible.
Citation: `db/schema.rb:74-76`
Anchor: schema foreign keys
Also cited: `db/migrate/20230106035813_create_comments.rb:5-6`

## RULE-014 — User and follower schema constraints

Given: The users table
When: Rows are inserted
Then: Duplicates of username or email are rejected by the unique indexes; image and bio may be null

Edge cases: The followers join table (20230103085447 migration, lines 3-11) has nullable follower_id and following_id, indexes on each, and no unique pair constraint.
Citation: `db/migrate/20221220075745_create_users.rb:3-16`
Anchor: CreateUsers.change

## RULE-015 — Article belongs to an author

Given: An authenticated user submits an article
When: the article is valid
Then: It is saved with user = current user, then tags are synced and the article is returned

Edge cases: tagList is excluded from the attributes and handled separately; Article is saved before tags sync, so there is no transaction; A missing tagList makes sync_tags raise on nil
Citation: `app/controllers/articles_controller.rb:25-35`
Anchor: ArticlesController#create

## RULE-023 — Favorites are a join table with no uniqueness

Given: A user favorites an article
When: The same pair is inserted again
Then: The index is non-unique, so the database allows a duplicate

Edge cases: The same pair can be inserted twice unless the controller prevents it.
Citation: `db/schema.rb:32-36`
Anchor: create_table articles_users

## RULE-024 — Follow relationship record

Given: A user follows another
When: The follow is saved
Then: A followers row is created with follower_id and following_id

Edge cases: There is no constraint against duplicate follows, null ids or self-follow.
Citation: `db/schema.rb:48-53`
Anchor: create_table followers

## RULE-025 — Comment record lifecycle and timestamps

Given: A comment is stored
When: It is created, or modified later
Then: created_at and updated_at are set automatically. No states or soft delete exist.

Edge cases: No update action exists in the controller, so a comment cannot be edited; Deleting an article or user with comments is blocked by the foreign keys unless dependent handling exists elsewhere
Citation: `db/migrate/20230106035813_create_comments.rb:3-8`
Anchor: CreateComments.change

## RULE-026 — Seed demo users

Given: db:seed is run
When: The seed file executes
Then: John, Steve and Jenna are created with the password 'se****'

Edge cases: User.create with an array doesn't raise on validation failure, so rerunning on an existing database silently skips duplicates.
Citation: `db/seeds.rb:1-5`

## RULE-029 — Passwords stored only as a digest

Given: A user registers
When: The record is persisted
Then: Only password_digest is saved

Edge cases: The seeds pass a password attribute, which implies has_secure_password in the User model. That model is outside this module.
Citation: `db/schema.rb:65-65`
Anchor: create_table users

## RULE-044 — Application models share one abstract base

Given: A model extends ApplicationRecord
When: It is loaded
Then: It inherits ActiveRecord behavior

Edge cases: 
Citation: `app/models/application_record.rb:1-3`
Anchor: ApplicationRecord

## RULE-002 — Slug derived from title

Given: An article is saved
When: before_save runs
Then: slug = title.parameterize (lowercase, hyphen-separated)

Edge cases: Titles that differ only in punctuation or case give the same slug but pass the title uniqueness check
Citation: `app/models/article.rb:43-45`
Anchor: Article#generate_slug

## RULE-017 — Tags are find-or-create and attached

Given: A list of tag names
When: sync_tags runs
Then: Tag.find_or_create_by(name) is appended to the article's tags

Edge cases: Duplicate names in the list may attach the same tag twice, because the join table has no unique constraint; Tags are never removed or replaced on update (update ignores the tag list); Tags are never deleted
Citation: `app/models/article.rb:16-22`
Anchor: Article#sync_tags
