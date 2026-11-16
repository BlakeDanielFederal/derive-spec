# Spec Delta

## Purpose

Defines the core records, required fields, ownership links, uniqueness guarantees, credential storage, timestamps, demo seed data and minimal startup configuration that every other capability of the system builds on. Feature capabilities and operators rely on it as the baseline data and boot contract.

## ADDED Requirements

### Requirement: User requires username, email and password (RULE-009)
The system MUST reject saving a user when the username, email or password is blank, and the user MUST NOT be persisted. When a password confirmation is supplied, it MUST match the password.

**Legacy**: RULE-009 — `app/models/user.rb:6-7` in `User`

#### Scenario: Missing username
- **WHEN** a user is saved with a blank username
- **THEN** validation fails and the user is not saved

#### Scenario: Missing email
- **WHEN** a user is saved with a blank email
- **THEN** validation fails and the user is not saved

#### Scenario: Missing password
- **WHEN** a user is saved with a blank password
- **THEN** validation fails and the user is not saved

#### Scenario: Mismatched confirmation
- **WHEN** a user is saved with a password confirmation that differs from the password
- **THEN** validation fails and the user is not saved

### Requirement: Email and username unique on registration (RULE-010)
The system MUST reject the creation of a new user whose email or username matches an existing user, and the account MUST NOT be created.

**Legacy**: RULE-010 — `app/models/user.rb:8-8` in `User`

#### Scenario: Duplicate email on registration
- **WHEN** a new user is created with an email that an existing user already has
- **THEN** validation fails and the account is not created

#### Scenario: Duplicate username on registration
- **WHEN** a new user is created with a username that an existing user already has
- **THEN** validation fails and the account is not created

### Requirement: Storage rejects duplicate user email (RULE-011)
The persistent store MUST enforce uniqueness of user email and MUST reject a write that duplicates an existing user's email.

**Legacy**: RULE-011 — `db/migrate/20221220075745_create_users.rb:14-14` in `CreateUsers.change`; also cited `db/schema.rb:70-70`

#### Scenario: Duplicate email written
- **WHEN** a user is saved with an email that another user already has
- **THEN** the store rejects the write with a unique-index violation

### Requirement: Article must belong to an author (RULE-012)
The persistent store MUST require every article to reference an existing user as its author, and MUST reject an article with no author or an unknown author.

**Legacy**: RULE-012 — `db/migrate/20230104113934_create_articles.rb:8-8` in `CreateArticles.change`; also cited `db/schema.rb:74-74`

#### Scenario: Article without author
- **WHEN** an article is saved with no user reference
- **THEN** the store rejects the write with a NOT NULL or foreign-key violation

#### Scenario: Article with unknown author
- **WHEN** an article is saved with a user reference that matches no existing user
- **THEN** the store rejects the write with a foreign-key violation

#### Scenario: Deleting an author who has articles
- **WHEN** a user who has articles is deleted
- **THEN** the store blocks the deletion

### Requirement: Article requires title, description and body (RULE-014)
The system MUST reject creating or updating an article when its title, description or body is blank or missing, and MUST report an error for each missing field.

**Legacy**: RULE-014 — `app/models/article.rb:4-4` in `Article`

#### Scenario: Missing title on create
- **WHEN** an article is created with a blank title
- **THEN** validation fails with an error for the title and the article is not saved

#### Scenario: Missing body on update
- **WHEN** an existing article is updated so that its body is blank
- **THEN** validation fails with an error for the body and the change is not saved

#### Scenario: Missing description
- **WHEN** an article is saved with no description
- **THEN** validation fails with an error for the description

### Requirement: Article title unique on creation (RULE-015)
The system MUST reject the creation of a new article whose title matches an existing article's title, and the article MUST NOT be created.

**Legacy**: RULE-015 — `app/models/article.rb:5-5` in `Article`

#### Scenario: Duplicate title on create
- **WHEN** a new article is created with a title that an existing article already has
- **THEN** validation fails and the article is not created

### Requirement: Comment body required on creation (RULE-016)
The system MUST reject the creation of a new comment whose body is blank, and the comment MUST NOT be created.

**Legacy**: RULE-016 — `app/models/comment.rb:2-2` in `Comment`

#### Scenario: Blank comment body
- **WHEN** a new comment is created with a blank body
- **THEN** validation fails and the comment is not created

### Requirement: Comment belongs to a user and an article (RULE-017)
The system MUST reject saving a comment that lacks a user or an article.

**Legacy**: RULE-017 — `app/models/comment.rb:4-5` in `Comment`

#### Scenario: Comment without user
- **WHEN** a comment is saved with no user
- **THEN** validation fails and the comment is not saved

#### Scenario: Comment without article
- **WHEN** a comment is saved with no article
- **THEN** validation fails and the comment is not saved

### Requirement: Storage rejects duplicate username (RULE-019)
The persistent store MUST enforce uniqueness of username and MUST reject a write that duplicates an existing user's username.

**Legacy**: RULE-019 — `db/migrate/20221220075745_create_users.rb:13-13` in `CreateUsers.change`; also cited `db/schema.rb:71-71`

#### Scenario: Duplicate username written
- **WHEN** a user is saved with a username that another user already has
- **THEN** the store rejects the write with a unique-index violation

### Requirement: Unique tag name (RULE-020)
The persistent store MUST enforce uniqueness of tag names and MUST reject a write that duplicates an existing tag's name.

**Legacy**: RULE-020 — `db/migrate/20230105013511_create_tags.rb:9-9` in `CreateTags.change`; also cited `db/schema.rb:59-59`

#### Scenario: Duplicate tag name
- **WHEN** a tag is saved with a name that another tag already has
- **THEN** the store rejects the write with a unique-index violation

### Requirement: Comment must belong to an article and an author (RULE-021)
The persistent store MUST require every comment to reference an existing article and an existing user, and MUST reject a comment with a missing or unknown reference.

**Legacy**: RULE-021 — `db/migrate/20230106035813_create_comments.rb:5-6` in `CreateComments.change`; also cited `db/schema.rb:75-76`

#### Scenario: Comment with missing article reference
- **WHEN** a comment is saved with no article reference or one that matches no article
- **THEN** the store rejects the write with a NOT NULL or foreign-key violation

#### Scenario: Comment with missing author reference
- **WHEN** a comment is saved with no user reference or one that matches no user
- **THEN** the store rejects the write with a NOT NULL or foreign-key violation

#### Scenario: Deleting an article that has comments
- **WHEN** an article that has comments is deleted
- **THEN** the store blocks the deletion

### Requirement: Article-tag and favourite rows require both ids (RULE-022)
The persistent store MUST reject an article-tag row or an article-favourite row in which either identifier is null.

**Legacy**: RULE-022 — `db/schema.rb:26-36` in `create_table articles_tags / articles_users`

#### Scenario: Article-tag row missing tag id
- **WHEN** an article-tag row is saved with a null tag id
- **THEN** the store rejects the row

#### Scenario: Favourite row missing user id
- **WHEN** an article-favourite row is saved with a null user id
- **THEN** the store rejects the row

### Requirement: Follow relationship record (RULE-038)
The system MUST record a follow between two users as a row holding the follower's id and the followed user's id, and the store MUST support lookup by either id.

**Legacy**: RULE-038 — `db/migrate/20230103085447_create_join_table_followers.rb:3-11` in `CreateJoinTableFollowers.change`; also cited `db/schema.rb:48-53`

#### Scenario: User follows another user
- **WHEN** a user follows another user and the follow is recorded
- **THEN** a row is created holding the follower id and the following id

### Requirement: Article-tag association (RULE-039)
The system MUST record the tagging of an article as a row holding the article id and the tag id.

**Legacy**: RULE-039 — `db/migrate/20230105020019_create_join_table_articles_tags.rb:3-5` in `CreateJoinTableArticlesTags.change`

#### Scenario: Article is tagged
- **WHEN** an article is tagged and the link is recorded
- **THEN** a row with the article id and tag id is inserted into the article-tag association

### Requirement: Article favourites association (RULE-040)
The system MUST record a user's favouriting of an article as a row holding the article id and the user id, and the store MUST support lookup by the article and user pair.

**Legacy**: RULE-040 — `db/migrate/20230105054435_create_join_table_articles_users.rb:3-5` in `CreateJoinTableArticlesUsers.change`

#### Scenario: User favourites an article
- **WHEN** a user favourites an article and the favourite is recorded
- **THEN** a row with the article id and user id is inserted into the favourites association

### Requirement: Created and updated timestamps (RULE-042)
The system MUST automatically set created and updated times on persisted main records (users, articles, comments, tags), and both times MUST always have a value.

**Legacy**: RULE-042 — `db/migrate/20221220075745_create_users.rb:10-10` in `CreateUsers#change`

#### Scenario: Record created
- **WHEN** a main record is created
- **THEN** its created and updated times are set automatically

#### Scenario: Record updated
- **WHEN** a main record is updated
- **THEN** its updated time is set automatically

### Requirement: Seed demo users (RULE-045)
The seed procedure MUST create three demo users, John, Steve and Jenna, with emails john@email.com, steve@email.com and jenna@email.com. All three MUST share one demo password. The seed data MUST be used for non-production purposes only.

**Legacy**: RULE-045 — `db/seeds.rb:1-5`

#### Scenario: Seed run on empty data
- **WHEN** the seed procedure runs against an empty user store
- **THEN** three users are created with the listed usernames and emails and the shared demo password

#### Scenario: Seed run when a demo user exists
- **WHEN** the seed procedure runs and a demo user already exists
- **THEN** the existing user is not duplicated and the seed procedure continues without raising an error

### Requirement: Password stored as digest (RULE-048)
The system MUST persist a user's credential only as a one-way password digest and MUST NOT store the plain-text password.

**Legacy**: RULE-048 — `db/migrate/20221220075745_create_users.rb:6-6` in `CreateUsers.change`; also cited `db/schema.rb:65-65`

#### Scenario: User credentials persisted
- **WHEN** a user account with a password is saved
- **THEN** only the password digest is stored for the credential

### Requirement: Optional profile image and bio (RULE-085)
The system MUST accept a new or updated user whose profile image or bio is empty.

**Legacy**: RULE-085 — `db/migrate/20221220075745_create_users.rb:15-16` in `CreateUsers.change`

#### Scenario: User without image or bio
- **WHEN** a user is created or updated with an empty image and an empty bio
- **THEN** the record is accepted

### Requirement: Rails 7.0 framework defaults (RULE-072)
The service MUST apply the framework default settings of Rails 7.0 at startup, unless an environment-specific configuration overrides them.

**Legacy**: RULE-072 — `config/application.rb:12-12` in `Realworld::Application`

#### Scenario: Boot without overrides
- **WHEN** the application boots and no environment override exists for a setting
- **THEN** the Rails 7.0 default for that setting applies

#### Scenario: Boot with an override
- **WHEN** the application boots and an environment file overrides a setting
- **THEN** the overridden value applies

### Requirement: API-only request pipeline (RULE-057)
The service MUST process requests through an API-only pipeline that loads only API-suitable middleware, so session, cookie and flash handling are absent unless explicitly added.

**Legacy**: RULE-057 — `config/application.rb:25-25` in `Realworld::Application`

#### Scenario: Request processed
- **WHEN** a request is processed by the running service
- **THEN** no session, cookie or flash handling is applied to it

### Requirement: Signing secret source (RULE-047)
The service MUST use the application's configured secret key base, converted to a string, as the key for signing tokens.

**Legacy**: RULE-047 — `app/controllers/concerns/json_web_token.rb:6-6` in `JsonWebToken`

#### Scenario: Secret configured
- **WHEN** the token-signing component is loaded and the application has a secret key base
- **THEN** the signing key is that secret key base as a string
