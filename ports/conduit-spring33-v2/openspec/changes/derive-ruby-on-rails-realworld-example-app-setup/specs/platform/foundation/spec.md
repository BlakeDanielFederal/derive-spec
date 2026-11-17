# Spec Delta

## Purpose

Defines the persistent records and integrity constraints that every Conduit feature relies on. It covers users, articles, comments, tags and the follow, article-tag and favorite association records. It also covers required fields, unique keys, referential integrity, timestamps, password digest storage and demo seed data.

## ADDED Requirements

### Requirement: User required fields (RULE-007)
The system MUST reject saving a user whose username, email or password is blank. The password MUST be hashed on save, and when a password confirmation is supplied it MUST match the password.

**Legacy**: RULE-007 — `app/models/user.rb:6-7` in `User`

#### Scenario: Blank required field
- **WHEN** a user is saved with a blank username, email or password
- **THEN** validation fails and the user is not saved

#### Scenario: Mismatched password confirmation
- **WHEN** a user is saved with a password confirmation that differs from the password
- **THEN** validation fails and the user is not saved

#### Scenario: Valid user
- **WHEN** a user is saved with a username, an email and a password
- **THEN** the user is saved and the password is stored only in hashed form

### Requirement: Unique username (RULE-008)
The system MUST reject a user whose username is already held by another user. Matching is exact and follows the database's collation.

**Legacy**: RULE-008 — `db/migrate/20221220075745_create_users.rb:13-13` in `CreateUsers.change`; also cited `db/schema.rb:71-71`

#### Scenario: Duplicate username
- **GIVEN** a user with a given username exists
- **WHEN** another user is inserted with the same username
- **THEN** the database rejects the insert with a unique-index violation

### Requirement: Unique email (RULE-009)
The system MUST reject a user whose email is already held by another user.

**Legacy**: RULE-009 — `db/migrate/20221220075745_create_users.rb:14-14` in `CreateUsers.change`; also cited `db/schema.rb:70-70`

#### Scenario: Duplicate email
- **GIVEN** a user with a given email exists
- **WHEN** another user is inserted with the same email
- **THEN** the database rejects the insert with a unique-index violation

### Requirement: Article belongs to a required author (RULE-010)
The system MUST require every article to reference an existing user as its author.

**Legacy**: RULE-010 — `db/migrate/20230104113934_create_articles.rb:8-8` in `CreateArticles.change`; also cited `db/schema.rb:19-19`

#### Scenario: Missing author
- **WHEN** an article is created with a NULL user_id
- **THEN** the database rejects the insert

#### Scenario: Nonexistent author
- **WHEN** an article is created with a user_id that refers to no existing user
- **THEN** the database rejects the insert with a foreign-key violation

### Requirement: Referential integrity for articles and comments (RULE-011)
The system MUST enforce foreign keys from articles to users, from comments to articles and from comments to users. Referenced rows MUST NOT be removable while still referenced, because no cascading delete is defined.

**Legacy**: RULE-011 — `db/schema.rb:74-76` in `module level`

#### Scenario: Reference to a missing row
- **WHEN** an article or comment is written referencing a user or article that does not exist
- **THEN** the database rejects the write with a foreign-key violation

#### Scenario: Delete of a referenced row
- **WHEN** a user or article that is still referenced by an article or comment is deleted
- **THEN** the database rejects the delete with a foreign-key violation

### Requirement: Unique tag name (RULE-017)
The system MUST reject a tag whose name is already held by another tag.

**Legacy**: RULE-017 — `db/migrate/20230105013511_create_tags.rb:9-9` in `CreateTags.change`; also cited `db/schema.rb:59-59`

#### Scenario: Duplicate tag name
- **GIVEN** a tag with a given name exists
- **WHEN** another tag with the same name is inserted
- **THEN** the database rejects the insert

### Requirement: Comment requires an article and an author (RULE-018)
The system MUST require every comment to reference an existing article and an existing user.

**Legacy**: RULE-018 — `db/migrate/20230106035813_create_comments.rb:5-6` in `CreateComments.change`; also cited `db/schema.rb:40-41`

#### Scenario: Missing article or author
- **WHEN** a comment is created with a NULL article_id or user_id
- **THEN** the database rejects the insert

#### Scenario: Reference to a missing row
- **WHEN** a comment is created with an article_id or user_id that refers to no existing row
- **THEN** the database rejects the insert with a foreign-key violation

### Requirement: Follow relationship record (RULE-036)
The system MUST store a follow as a followers row holding a follower_id and a following_id, with no timestamps.

**Legacy**: RULE-036 — `db/migrate/20230103085447_create_join_table_followers.rb:3-11` in `CreateJoinTableFollowers.change`; also cited `db/schema.rb:48-53`

#### Scenario: Recording a follow
- **GIVEN** user A follows user B
- **WHEN** the follow is recorded
- **THEN** a followers row is stored with follower_id and following_id

### Requirement: Article-tag association (RULE-037)
The system MUST store each tagging of an article as a row in the articles_tags join table, holding an article_id and a tag_id that are both required.

**Legacy**: RULE-037 — `db/migrate/20230105020019_create_join_table_articles_tags.rb:3-5` in `CreateJoinTableArticlesTags.change`; also cited `db/schema.rb:26-30`

#### Scenario: Tagging an article
- **GIVEN** an article is tagged
- **WHEN** the tag link is saved
- **THEN** a row is added to articles_tags with the article_id and tag_id

### Requirement: Article favorites association (RULE-038)
The system MUST store each link between a user and an article as a row in the articles_users join table, holding an article_id and a user_id that are both required, with no timestamps.

**Legacy**: RULE-038 — `db/migrate/20230105054435_create_join_table_articles_users.rb:3-5` in `CreateJoinTableArticlesUsers.change`; also cited `db/schema.rb:32-36`

#### Scenario: Linking a user to an article
- **GIVEN** a user is linked to an article
- **WHEN** the link is saved
- **THEN** a row is added to articles_users with article_id and user_id

### Requirement: Record creation and update timestamps (RULE-040)
The system MUST set non-null created_at and updated_at values on every record in the main tables when it is created or updated. The follow and association tables MUST NOT carry timestamps.

**Legacy**: RULE-040 — `db/schema.rb:20-21` in `create_table articles`

#### Scenario: Saving a record
- **WHEN** a record in a main table is created or updated
- **THEN** its created_at and updated_at values are set

#### Scenario: Association record
- **WHEN** a follow, article-tag or article-user row is stored
- **THEN** the row carries no timestamps

### Requirement: Seed demo users (RULE-041)
The seed task MUST create three demo users: John (john@email.com), Steve (steve@email.com) and Jenna (jenna@email.com). Their passwords MUST be set through the password attribute. Seeding is intended for non-production environments.

**Legacy**: RULE-041 — `db/seeds.rb:1-5`

#### Scenario: Running the seed task
- **WHEN** the seed task runs against an empty database
- **THEN** three users named John, Steve and Jenna are created with the listed emails and hashed passwords

### Requirement: Password stored as a digest (RULE-043)
The system MUST persist a user's password only as a digest string and MUST NOT store the plain password.

**Legacy**: RULE-043 — `db/migrate/20221220075745_create_users.rb:6-6` in `CreateUsers.change`; also cited `db/schema.rb:65-65`

#### Scenario: Persisting a registered user
- **GIVEN** a user is registered
- **WHEN** the record is persisted
- **THEN** only a password_digest string is stored

### Requirement: Optional profile image and bio (RULE-061)
The system MUST allow a user to be created without an image or a bio. The bio MUST accept text of any length.

**Legacy**: RULE-061 — `db/migrate/20221220075745_create_users.rb:15-16` in `CreateUsers.change`

#### Scenario: User created without image or bio
- **GIVEN** a user is created
- **WHEN** no image or bio is supplied
- **THEN** the record is stored with NULL in the image and bio columns
