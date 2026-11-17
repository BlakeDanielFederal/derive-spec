<!-- exported by ds2 handoff from run run-20261117-023154 at 2026-11-17T02:58:21+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-ruby-on-rails-realworld-example-app-setup

The implementation order is in `openspec/INDEX.md`. No dependencies.

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-007 — User required fields

Given: A user is being saved
When: username, email or password is blank
Then: Validation fails; has_secure_password hashes the password and adds its own checks, including a password confirmation match when one is supplied

Edge cases: none
Citation: `app/models/user.rb:6-7`
Anchor: User

## RULE-008 — Unique username

Given: A user with a given username already exists
When: Another user is inserted with the same username
Then: The database rejects the insert with a unique-index violation

Edge cases: None handled in this file. NULL usernames are allowed because the column has no NOT NULL constraint.
Citation: `db/migrate/20221220075745_create_users.rb:13-13`
Anchor: CreateUsers.change
Also cited: `db/schema.rb:71-71`

## RULE-009 — Unique email

Given: A user with a given email already exists
When: Another user is inserted with the same email
Then: The database rejects the insert with a unique-index violation

Edge cases: NULL emails are not blocked by the schema.
Citation: `db/migrate/20221220075745_create_users.rb:14-14`
Anchor: CreateUsers.change
Also cited: `db/schema.rb:70-70`

## RULE-010 — Article belongs to a required author

Given: An article is created
When: user_id is NULL or refers to a user that does not exist
Then: The database rejects the insert with a NOT NULL or foreign-key violation

Edge cases: A user who still has articles cannot be deleted, because the foreign key has no cascade.
Citation: `db/migrate/20230104113934_create_articles.rb:8-8`
Anchor: CreateArticles.change
Also cited: `db/schema.rb:19-19`

## RULE-011 — Referential integrity for articles and comments

Given: An article or comment references a user or article
When: The referenced row does not exist, or it is deleted while still referenced
Then: The database rejects the write or the delete with a foreign key violation

Edge cases: Nothing is declared for articles_tags, articles_users or followers, so orphan rows are possible there. Deleting an article or user that has comments is blocked unless application code deletes the dependents first.
Citation: `db/schema.rb:74-76`
Anchor: module level

## RULE-017 — Unique tag name

Given: A tag with a given name exists
When: Another tag with the same name is inserted
Then: The database rejects the insert

Edge cases: A NULL name is allowed. Matching is case-sensitive, depending on the collation.
Citation: `db/migrate/20230105013511_create_tags.rb:9-9`
Anchor: CreateTags.change
Also cited: `db/schema.rb:59-59`

## RULE-018 — Comment requires an article and an author

Given: A comment is created
When: article_id or user_id is NULL or refers to a missing row
Then: The database rejects the insert

Edge cases: An article or user that has comments cannot be deleted unless the application removes the comments first, because there is no cascade.
Citation: `db/migrate/20230106035813_create_comments.rb:5-6`
Anchor: CreateComments.change
Also cited: `db/schema.rb:40-41`

## RULE-036 — Follow relationship record

Given: User A follows user B
When: The follow is recorded
Then: A followers row is stored with follower_id and following_id

Edge cases: None handled. The schema does not prevent duplicate follows, self-follows, orphaned ids or NULL ids.
Citation: `db/migrate/20230103085447_create_join_table_followers.rb:3-11`
Anchor: CreateJoinTableFollowers.change
Also cited: `db/schema.rb:48-53`

## RULE-037 — Article-tag association

Given: An article is tagged
When: The tag link is saved
Then: A row is added to the articles_tags join table

Edge cases: None.
Citation: `db/migrate/20230105020019_create_join_table_articles_tags.rb:3-5`
Anchor: CreateJoinTableArticlesTags.change
Also cited: `db/schema.rb:26-30`

## RULE-038 — Article favorites (article-user association)

Given: A user is linked to an article
When: The link is saved
Then: A row is added to articles_users with article_id and user_id

Edge cases: None. Duplicate pairs are allowed.
Citation: `db/migrate/20230105054435_create_join_table_articles_users.rb:3-5`
Anchor: CreateJoinTableArticlesUsers.change
Also cited: `db/schema.rb:32-36`

## RULE-040 — Record creation and update timestamps

Given: A record is created or updated
When: It is saved
Then: created_at and updated_at must be set

Edge cases: Join tables and followers have no timestamps, so there is no record of when a favorite, tag link or follow happened.
Citation: `db/schema.rb:20-21`
Anchor: create_table articles

## RULE-041 — Seed demo users

Given: The seed task is run
When: db:seed executes
Then: Three users are created. Their passwords are set through the password attribute.

Edge cases: User.create with an array does not raise on validation failure. If the data is already seeded, the uniqueness validations or indexes fail silently and no duplicates are created. The seed is not idempotent in any explicit way.
Citation: `db/seeds.rb:1-5`

## RULE-043 — Password stored as a digest

Given: A user is registered
When: The record is persisted
Then: Only a password_digest string is stored

Edge cases: None.
Citation: `db/migrate/20221220075745_create_users.rb:6-6`
Anchor: CreateUsers.change
Also cited: `db/schema.rb:65-65`

## RULE-061 — Optional profile image and bio

Given: A user is created
When: No image or bio is supplied
Then: The record is stored with NULL in those columns

Edge cases: These calls only restate the default, because columns are nullable by default.
Citation: `db/migrate/20221220075745_create_users.rb:15-16`
Anchor: CreateUsers.change
