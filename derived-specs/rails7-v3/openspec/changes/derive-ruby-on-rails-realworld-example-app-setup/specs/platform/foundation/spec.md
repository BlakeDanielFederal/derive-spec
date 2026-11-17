# Spec Delta

## Purpose

Defines the core records and persistence constraints of the service: users, articles, comments, tags, favorites and follows. It also covers identity and uniqueness guards, digest-only password storage, article ownership, slug derivation, tag find-or-create, and demo seed data. Every later feature relies on these guarantees.

## ADDED Requirements

### Requirement: User required fields and uniqueness (RULE-006)
The system MUST reject saving a user whose username, email or password is blank. On creation, the system MUST also reject a user whose email or username already exists. Rejections MUST be returned to API clients as errors with HTTP 422.

**Legacy**: RULE-006 — `app/models/user.rb:6-8` in `User`; also cited `db/schema.rb:70-70`, `db/schema.rb:71-71`

#### Scenario: Blank required field
- **WHEN** a user is saved with a blank username, email or password
- **THEN** the save fails and the errors are returned with HTTP 422

#### Scenario: Duplicate email on create
- **WHEN** a user is created with an email that already belongs to another user
- **THEN** creation fails and the errors are returned with HTTP 422

#### Scenario: Duplicate username on create
- **WHEN** a user is created with a username that already belongs to another user
- **THEN** creation fails and the errors are returned with HTTP 422

### Requirement: User and follower schema constraints (RULE-014)
The data store MUST reject a second user row with the same username or the same email. User image and bio MUST be optional. The followers table MUST store follower and following ids, indexed individually, with no unique constraint on the pair.

**Legacy**: RULE-014 — `db/migrate/20221220075745_create_users.rb:3-16` in `CreateUsers.change`

#### Scenario: Duplicate username or email at the data store
- **WHEN** a user row is inserted whose username or email equals an existing row's
- **THEN** the data store rejects the insert

#### Scenario: Optional profile fields
- **WHEN** a user is stored without image or bio
- **THEN** the row is stored with those values empty

### Requirement: Passwords stored only as a digest (RULE-029)
The system MUST persist only a digest of a user's password and MUST NOT store the password itself.

**Legacy**: RULE-029 — `db/schema.rb:65-65` in `create_table users`

#### Scenario: Registration stores a digest
- **WHEN** a user registers with a password and the record is persisted
- **THEN** only the password digest is saved
- **THEN** the plain password is not present in the stored record

### Requirement: Article requires title, description and body (RULE-009)
The system MUST reject creating or updating an article whose title, description or body is blank. The rejection MUST be returned as errors with HTTP 422.

**Legacy**: RULE-009 — `app/models/article.rb:4-4` in `Article`

#### Scenario: Blank field on create
- **WHEN** an article is created with a blank title, description or body
- **THEN** the save fails and the errors are returned with HTTP 422

#### Scenario: Blank field on update
- **WHEN** an article is updated so that its title, description or body is blank
- **THEN** the save fails and the errors are returned with HTTP 422

### Requirement: Article title unique on create (RULE-010)
The system MUST reject creating an article whose title equals another article's title. The rejection MUST be returned as errors with HTTP 422.

**Legacy**: RULE-010 — `app/models/article.rb:5-5` in `Article`

#### Scenario: Duplicate title on create
- **WHEN** a new article is created with a title identical to an existing article's title
- **THEN** creation is rejected with HTTP 422 and errors

### Requirement: Article belongs to its author (RULE-015)
When an authenticated user submits a valid article, the system MUST save it owned by that user, then attach its tags and return the article. An article MUST always have an owning user.

**Legacy**: RULE-015 — `app/controllers/articles_controller.rb:25-35` in `ArticlesController#create`

#### Scenario: Valid article submitted
- **WHEN** an authenticated user submits a valid article with a tag list
- **THEN** the article is saved with the current user as its author
- **THEN** its tags are synced and the article is returned

### Requirement: Slug derived from title (RULE-002)
When an article is saved, the system MUST set its slug to the title converted to lowercase, hyphen-separated form.

**Legacy**: RULE-002 — `app/models/article.rb:43-45` in `Article#generate_slug`

#### Scenario: Slug generated on save
- **WHEN** an article titled "How To Train Your Dragon" is saved
- **THEN** its slug is "how-to-train-your-dragon"

### Requirement: Tag names are unique (RULE-012)
The data store MUST reject a tag whose name duplicates an existing tag's name. Tags with no name MAY be stored.

**Legacy**: RULE-012 — `db/schema.rb:59-59` in `create_table tags`

#### Scenario: Duplicate tag name
- **WHEN** a tag is inserted with a name that already exists
- **THEN** the data store rejects the insert

### Requirement: Tags are found or created and attached (RULE-017)
For each tag name supplied with an article, the system MUST reuse the existing tag with that name, or create it if none exists, and attach it to the article.

**Legacy**: RULE-017 — `app/models/article.rb:16-22` in `Article#sync_tags`

#### Scenario: Existing tag reused
- **WHEN** an article is submitted with a tag name that already exists
- **THEN** the existing tag is attached to the article and no new tag is created

#### Scenario: New tag created
- **WHEN** an article is submitted with a tag name that does not exist
- **THEN** a tag with that name is created and attached to the article

### Requirement: Articles and comments require existing owners (RULE-013)
The data store MUST reject an article whose user does not exist, and a comment whose article or user does not exist. The user reference on articles and the article and user references on comments MUST NOT be empty.

**Legacy**: RULE-013 — `db/schema.rb:74-76` in `schema foreign keys`; also cited `db/migrate/20230106035813_create_comments.rb:5-6`

#### Scenario: Article with unknown user
- **WHEN** an article is written with a user id that matches no user
- **THEN** the data store rejects the write

#### Scenario: Comment with unknown article
- **WHEN** a comment is written with an article id that matches no article
- **THEN** the data store rejects the write

#### Scenario: Comment with empty user reference
- **WHEN** a comment is written without a user id
- **THEN** the data store rejects the write

### Requirement: Comment timestamps recorded automatically (RULE-025)
The system MUST set a comment's created and updated times automatically when it is stored and refresh the updated time on modification. Comments MUST have no states and no soft delete.

**Legacy**: RULE-025 — `db/migrate/20230106035813_create_comments.rb:3-8` in `CreateComments.change`

#### Scenario: Comment created
- **WHEN** a comment is stored
- **THEN** its created and updated times are set automatically

### Requirement: Favorites stored as article-user pair records (RULE-023)
The system MUST store a favorite as a record pairing an article and a user. The data store MUST NOT enforce uniqueness on that pair.

**Legacy**: RULE-023 — `db/schema.rb:32-36` in `create_table articles_users`

#### Scenario: Favorite recorded
- **WHEN** a user favorites an article
- **THEN** a record pairing the article and the user is stored

#### Scenario: Same pair inserted again
- **WHEN** the same article and user pair is inserted a second time
- **THEN** the data store accepts the insert

### Requirement: Follow relationship record (RULE-024)
The system MUST store a follow as a record holding the follower id and the followed user id. The data store MUST NOT require non-null ids and MUST NOT enforce uniqueness on the pair.

**Legacy**: RULE-024 — `db/schema.rb:48-53` in `create_table followers`

#### Scenario: Follow saved
- **WHEN** a user follows another user and the follow is saved
- **THEN** a followers record with follower_id and following_id is created

### Requirement: Seed demo users (RULE-026)
When the seed process runs, the system MUST create three demo users named John, Steve and Jenna, all with the same development password. Seeding MUST be limited to non-production use. Re-running it on an existing database MUST NOT fail.

**Legacy**: RULE-026 — `db/seeds.rb:1-5`

#### Scenario: Seeding an empty database
- **WHEN** the seed process runs on an empty database
- **THEN** users John, Steve and Jenna exist

#### Scenario: Seeding again
- **WHEN** the seed process runs on a database that already has these users
- **THEN** the duplicates are skipped without raising an error

### Requirement: Application models share one abstract base (RULE-044)
All persisted application models MUST share one common abstract base that provides the standard persistence behavior. The base MUST NOT have a table of its own.

**Legacy**: RULE-044 — `app/models/application_record.rb:1-3` in `ApplicationRecord`

#### Scenario: Model extends the base
- **WHEN** a persisted model extends the shared base and is loaded
- **THEN** it has the standard persistence behavior
