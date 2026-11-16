<!-- exported by ds2 handoff from run run-20261116-035827 at 2026-11-16T04:24:14+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-ruby-on-rails-realworld-example-app-setup

The implementation order is in `openspec/INDEX.md`. No dependencies.

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-009 — User requires username, email and password

Given: A user being saved
When: username, email or password is blank
Then: Validation fails and the user is not saved

Edge cases: has_secure_password also requires password confirmation to match if one is given
Citation: `app/models/user.rb:6-7`
Anchor: User

## RULE-010 — Email and username unique on registration

Given: A new user
When: The email or username matches an existing user
Then: Validation fails and the account is not created

Edge cases: Only on create, so an update can change an email or username to a taken value
Citation: `app/models/user.rb:8-8`
Anchor: User

## RULE-011 — Unique email

Given: a user with an email already exists
When: another user is saved with the same email
Then: the database rejects the write with a unique-index violation

Edge cases: NULL emails are allowed at the database level. Case sensitivity depends on the database.
Citation: `db/migrate/20221220075745_create_users.rb:14-14`
Anchor: CreateUsers.change
Also cited: `db/schema.rb:70-70`

## RULE-012 — Article must belong to an author

Given: an article is saved
When: user_id is NULL or does not match an existing user
Then: the database rejects the write with a NOT NULL or foreign-key violation

Edge cases: The foreign key has no cascade. Deleting a user who has articles is blocked.
Citation: `db/migrate/20230104113934_create_articles.rb:8-8`
Anchor: CreateArticles.change
Also cited: `db/schema.rb:74-74`

## RULE-014 — Article requires title, description and body

Given: An article being created or updated
When: title, description or body is blank or missing
Then: Validation fails and the record is not saved (the model adds an error for each missing field)

Edge cases: Applies on create and on update
Citation: `app/models/article.rb:4-4`
Anchor: Article

## RULE-015 — Article title unique on creation

Given: A new article
When: Its title matches an existing article's title
Then: Validation fails and the article is not created

Edge cases: Checked only on create, so an update can change the title to a duplicate
Citation: `app/models/article.rb:5-5`
Anchor: Article

## RULE-016 — Comment body required on creation

Given: A new comment
When: body is blank
Then: Validation fails and the comment is not created

Edge cases: Checked only on create, so a comment could be updated to a blank body
Citation: `app/models/comment.rb:2-2`
Anchor: Comment

## RULE-017 — Comment belongs to a user and an article

Given: A comment being saved
When: user or article is missing
Then: Validation fails (belongs_to is required by default in Rails 5+ configs)

Edge cases: none
Citation: `app/models/comment.rb:4-5`
Anchor: Comment

## RULE-019 — Unique username

Given: a user with a username already exists
When: another user is saved with the same username
Then: the database rejects the write with a unique-index violation

Edge cases: None handled explicitly. NULL usernames are allowed because the column has no NOT NULL constraint.
Citation: `db/migrate/20221220075745_create_users.rb:13-13`
Anchor: CreateUsers.change
Also cited: `db/schema.rb:71-71`

## RULE-020 — Unique tag name

Given: a tag with a given name exists
When: another tag with the same name is saved
Then: the database rejects the write with a unique-index violation

Edge cases: A NULL name is allowed.
Citation: `db/migrate/20230105013511_create_tags.rb:9-9`
Anchor: CreateTags.change
Also cited: `db/schema.rb:59-59`

## RULE-021 — Comment must belong to an article and an author

Given: a comment is saved
When: article_id or user_id is NULL or references a missing record
Then: the database rejects the write with a NOT NULL or foreign-key violation

Edge cases: The body is nullable. There is no cascade, so deleting an article or user that has comments is blocked at the database level.
Citation: `db/migrate/20230106035813_create_comments.rb:5-6`
Anchor: CreateComments.change
Also cited: `db/schema.rb:75-76`

## RULE-022 — Article, tag and favourite join rows require both ids

Given: a join row
When: either id is null
Then: the database rejects the row

Edge cases: There are no foreign keys and no uniqueness on these tables, so duplicate pairs and orphaned ids are allowed. The articles_tags index at line 29 is built on quoted literal strings, not on the columns.
Citation: `db/schema.rb:26-36`
Anchor: create_table articles_tags / articles_users

## RULE-038 — Follow relationship record

Given: a user follows another user
When: the follow is recorded
Then: a followers row is created with follower_id and following_id

Edge cases: Both ids are explicitly nullable.
Citation: `db/migrate/20230103085447_create_join_table_followers.rb:3-11`
Anchor: CreateJoinTableFollowers.change
Also cited: `db/schema.rb:48-53`

## RULE-039 — Article-tag association

Given: an article is tagged
When: the link is recorded
Then: a row with article_id and tag_id is inserted into articles_tags

Edge cases: create_join_table makes both ids NOT NULL by default. There is no foreign key and no unique constraint, so duplicate links are possible.
Citation: `db/migrate/20230105020019_create_join_table_articles_tags.rb:3-5`
Anchor: CreateJoinTableArticlesTags.change

## RULE-040 — Article favorites association

Given: a user favorites an article
When: the favorite is recorded
Then: a row with article_id and user_id is inserted into articles_users

Edge cases: Both columns are NOT NULL by default. There is no foreign key and no uniqueness, so duplicate favorites are possible.
Citation: `db/migrate/20230105054435_create_join_table_articles_users.rb:3-5`
Anchor: CreateJoinTableArticlesUsers.change

## RULE-042 — Created/updated timestamps

Given: a record is created or updated
When: it is persisted
Then: created_at and updated_at are set automatically

Edge cases: The followers table and both join tables have no timestamps.
Citation: `db/migrate/20221220075745_create_users.rb:10-10`
Anchor: CreateUsers#change

## RULE-045 — Seed demo users

Given: the seed script is run
When: User.create is called with three attribute hashes
Then: three users are created, each with the password "secret"

Edge cases: User.create does not raise on failure. If a user fails validation or hits the unique index, it is silently skipped. Re-running the seed is not idempotent but is protected by the uniqueness rules.
Citation: `db/seeds.rb:1-5`

## RULE-048 — Password stored as digest

Given: a user account
When: credentials are persisted
Then: only the password_digest string column holds the credential

Edge cases: The column is nullable, so the database does not require a password.
Citation: `db/migrate/20221220075745_create_users.rb:6-6`
Anchor: CreateUsers.change
Also cited: `db/schema.rb:65-65`

## RULE-085 — Optional profile image and bio

Given: a new or updated user
When: image or bio is empty
Then: the record is still accepted

Edge cases: These calls are redundant, because columns are nullable by default.
Citation: `db/migrate/20221220075745_create_users.rb:15-16`
Anchor: CreateUsers.change

## RULE-072 — Rails 7.0 framework defaults

Given: The app is configured
When: It boots
Then: Rails 7.0 default settings apply unless overridden in the environment files

Edge cases: none
Citation: `config/application.rb:12-12`
Anchor: Realworld::Application

## RULE-057 — API-only request pipeline

Given: The Rails app boots
When: Requests are processed
Then: Only API-suitable middleware is loaded, so session, cookie and flash middleware are absent unless added elsewhere

Edge cases: none
Citation: `config/application.rb:25-25`
Anchor: Realworld::Application

## RULE-047 — Signing secret source

Given: The module is loaded
When: the constant SECRET_KEY is set
Then: it is the application's secret_key_base converted to a string

Edge cases: If secret_key_base is nil, to_s gives an empty string, so tokens would be signed with an empty key and no error is raised
Citation: `app/controllers/concerns/json_web_token.rb:6-6`
Anchor: JsonWebToken
