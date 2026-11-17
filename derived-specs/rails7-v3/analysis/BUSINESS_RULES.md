# Business Rules — ruby-on-rails-realworld-example-app

At extraction: 46 confirmed rules (7 P0); later stages may add or correct rules below. Each citation was checked by a second agent that read the cited lines; 2 candidate rules were refuted and left out.

| ID | Name | Category | Priority | Source | Confidence |
|---|---|---|---|---|---|
| RULE-001 | Token lifetime | Calculation | P1 | `app/controllers/concerns/json_web_token.rb:8-11` | High |
| RULE-002 | Slug derived from title | Calculation | P1 | `app/models/article.rb:43-45` | Medium |
| RULE-003 | Favorites count and favorited flag | Calculation | P2 | `app/models/article.rb:32-39` | High |
| RULE-004 | Bearer token required on protected endpoints | Validation | P0 | `app/controllers/application_controller.rb:4-18` | Medium |
| RULE-005 | Login with email and password | Validation | P0 | `app/controllers/authentication_controller.rb:4-13` | High |
| RULE-006 | User required fields and uniqueness | Validation | P0 | `app/models/user.rb:6-8` | Medium |
| RULE-007 | Comment creation reject path | Validation | P1 | `app/controllers/comments_controller.rb:11-15` | Medium |
| RULE-008 | Article must exist for comment actions | Validation | P1 | `app/controllers/comments_controller.rb:24-26` | Medium |
| RULE-009 | Article requires title, description, body | Validation | P1 | `app/models/article.rb:4-4` | High |
| RULE-010 | Article title unique on create | Validation | P1 | `app/models/article.rb:5-5` | Medium |
| RULE-011 | Articles have no required title, slug or body at the DB level | Validation | P1 | `db/schema.rb:14-24` | Medium |
| RULE-012 | Tag names are unique | Validation | P1 | `db/schema.rb:59-59` | High |
| RULE-013 | Articles, comments and the users who own them are required and enforced | Validation | P1 | `db/schema.rb:74-76` | High |
| RULE-014 | User and follower schema constraints | Validation | P2 | `db/migrate/20221220075745_create_users.rb:3-16` | High |
| RULE-015 | Article belongs to an author | Lifecycle | P0 | `app/controllers/articles_controller.rb:25-35` | Medium |
| RULE-016 | Update own profile | Lifecycle | P1 | `app/controllers/users_controller.rb:18-24` | Medium |
| RULE-017 | Tags are find-or-create and attached | Lifecycle | P1 | `app/models/article.rb:16-22` | Medium |
| RULE-018 | Favorite an article idempotently | Lifecycle | P1 | `app/models/article.rb:24-26` | High |
| RULE-019 | Unfavorite an article | Lifecycle | P1 | `app/models/article.rb:28-30` | High |
| RULE-020 | Cascade deletion of user content | Lifecycle | P1 | `app/models/user.rb:22-23` | Medium |
| RULE-021 | Follow a user | Lifecycle | P1 | `app/models/user.rb:29-31` | Medium |
| RULE-022 | Unfollow a user | Lifecycle | P1 | `app/models/user.rb:33-35` | High |
| RULE-023 | Favorites are a join table with no uniqueness | Lifecycle | P1 | `db/schema.rb:32-36` | Medium |
| RULE-024 | Follow relationship record | Lifecycle | P1 | `db/schema.rb:48-53` | Medium |
| RULE-025 | Comment record lifecycle and timestamps | Lifecycle | P2 | `db/migrate/20230106035813_create_comments.rb:3-8` | Medium |
| RULE-026 | Seed demo users | Lifecycle | P2 | `db/seeds.rb:1-5` | High |
| RULE-027 | Only the owner can delete an article | Policy | P0 | `app/controllers/articles_controller.rb:49-55` | Medium |
| RULE-028 | Only the author can delete a comment | Policy | P0 | `app/controllers/comments_controller.rb:19-19` | Medium |
| RULE-029 | Passwords stored only as a digest | Policy | P0 | `db/schema.rb:65-65` | Medium |
| RULE-030 | Resource ownership check | Policy | P1 | `app/controllers/application_controller.rb:20-22` | High |
| RULE-031 | Feed of followed users' articles | Policy | P1 | `app/controllers/articles_controller.rb:15-19` | Low |
| RULE-032 | Only the owner can update an article | Policy | P1 | `app/controllers/articles_controller.rb:37-47` | Medium |
| RULE-033 | Article listing, newest first, with filters | Policy | P1 | `app/controllers/articles_controller.rb:4-13` | Medium |
| RULE-034 | Article lookup by slug | Policy | P1 | `app/controllers/articles_controller.rb:71-73` | Medium |
| RULE-035 | Comment listing is unscoped | Policy | P1 | `app/controllers/comments_controller.rb:4-6` | High |
| RULE-036 | Comment authorship stamped from the current user | Policy | P1 | `app/controllers/comments_controller.rb:9-9` | Medium |
| RULE-037 | Profile lookup and follow endpoints | Policy | P1 | `app/controllers/profiles_controller.rb:2-19` | Medium |
| RULE-038 | Unauthenticated sign-up | Policy | P1 | `app/controllers/users_controller.rb:2-16` | Medium |
| RULE-039 | Public user serialization | Policy | P1 | `app/models/user.rb:37-39` | High |
| RULE-040 | Unscoped duplicate resource routes | Policy | P1 | `config/routes.rb:2-4` | Medium |
| RULE-041 | API routes and auth surface | Policy | P1 | `config/routes.rb:5-26` | Medium |
| RULE-042 | Tag list is public | Policy | P2 | `app/controllers/tags_controller.rb:2-6` | High |
| RULE-043 | Current user view | Policy | P2 | `app/controllers/users_controller.rb:4-6` | High |
| RULE-044 | Application models share one abstract base | Policy | P2 | `app/models/application_record.rb:1-3` | High |
| RULE-045 | Comment JSON hides ids and adds author and following flag | Policy | P2 | `app/models/comment.rb:7-12` | Medium |
| RULE-046 | Article-tag association has a malformed index | Policy | P2 | `db/schema.rb:26-30` | High |

## Calculation

### RULE-001: Token lifetime
**Category:** Calculation
**Priority:** P1
**Source:** `app/controllers/concerns/json_web_token.rb:8-11`
**Anchor:** JsonWebToken.encode
**Plain English:** Access tokens expire 48 hours after issue.
**Specification:**
  Given A login
  When  A token is issued
  Then  exp = now + 48 hours, as epoch seconds, in the payload; signed with the application secret (library-default HMAC algorithm)
**Parameters:** 48.hours; secret = Rails secret_key_base (not shown)
**Edge cases handled:** Expiry is enforced at decode by the JWT library, which raises on expired tokens
**Confidence:** High

### RULE-002: Slug derived from title
**Category:** Calculation
**Priority:** P1
**Source:** `app/models/article.rb:43-45`
**Anchor:** Article#generate_slug
**Plain English:** The article's URL slug is regenerated from its title on every save.
**Specification:**
  Given An article is saved
  When  before_save runs
  Then  slug = title.parameterize (lowercase, hyphen-separated)
  And   The slug changes when the title is updated, so old URLs break
**Parameters:** transform: String#parameterize
**Edge cases handled:** Titles that differ only in punctuation or case give the same slug but pass the title uniqueness check
**Suspected defect:** Different titles can yield the same slug, and the slug index is non-unique.
**Confidence:** Medium — Should old slugs keep working after a title change? Should slug collisions be prevented?

### RULE-003: Favorites count and favorited flag
**Category:** Calculation
**Priority:** P2
**Source:** `app/models/article.rb:32-39`
**Anchor:** Article#as_json
**Plain English:** An article's JSON shows the author, whether the viewer favorited it, the favorites count and the tag names.
**Specification:**
  Given An article being rendered
  When  as_json runs
  Then  favoritesCount = users.count, favorited = users.include?(current_user), tagList = tag names, id and user_id are omitted
**Edge cases handled:** With no current user, favorited is false
**Confidence:** High

## Validation

### RULE-004: Bearer token required on protected endpoints
**Category:** Validation
**Priority:** P0
**Source:** `app/controllers/application_controller.rb:4-18`
**Anchor:** ApplicationController.authorize_request
**Plain English:** Every request must carry a valid signed token for an existing user unless the endpoint is explicitly public.
**Specification:**
  Given A request to any endpoint not exempted from authorization
  When  The Authorization header token is missing, undecodable, badly signed, expired, or names a user that no longer exists
  Then  Respond 401 with {errors:'Unauthorized'}; otherwise the user is loaded as the current user
**Parameters:** Header format: last space-separated word of Authorization header is the token (any scheme prefix accepted)
**Edge cases handled:** Deleted user (RecordNotFound) and JWT::DecodeError both give 401. A missing header passes nil to decode, which is assumed to raise a JWT::DecodeError.
**Suspected defect:** The scheme prefix is ignored, so any word before the token is accepted. A token payload without user_id would call User.find(nil), which raises RecordNotFound and returns 401.
**Confidence:** Medium — Is a missing Authorization header meant to always return 401? The code passes nil to JWT.decode and relies on the JWT library to raise a decode error.

### RULE-005: Login with email and password
**Category:** Validation
**Priority:** P0
**Source:** `app/controllers/authentication_controller.rb:4-13`
**Anchor:** AuthenticationController.login
**Plain English:** Users sign in with email and password and receive a token plus their public profile fields.
**Specification:**
  Given An email and password
  When  A user with that email exists and the password authenticates
  Then  Respond 200 with the user's email, username, bio and image plus a token; otherwise respond 401 with {error:'Unauthorized'}
**Edge cases handled:** An unknown email gives the same 401 as a wrong password because of the safe-navigation operator, so account existence is not revealed. Email lookup is exact and case-sensitive.
**Confidence:** High

### RULE-006: User required fields and uniqueness
**Category:** Validation
**Priority:** P0
**Source:** `app/models/user.rb:6-8`
**Also cited:** db/schema.rb:70-70; db/schema.rb:71-71
**Anchor:** User
**Plain English:** Username, email and password are required, and email and username must be unique.
**Specification:**
  Given A user being saved
  When  Username, email or password is blank, or on create the email or username already exists
  Then  Save fails and errors are returned (422 from the controllers)
**Parameters:** No format, length, or case-normalization rules
**Edge cases handled:** The database also has unique indexes on username and email (migration lines 13-14). Uniqueness is case-sensitive by default, and the model check runs only on create.
**Suspected defect:** Password presence is validated on every save, so updating a user without supplying a password fails. The password is not stored in plain text and is nil on a reloaded user. Uniqueness is not checked on update, so changing to a taken email or username triggers a DB unique-index error (a 500) instead of a 422. No password length minimum.
**Confidence:** Medium — Should email be validated for format and compared case-insensitively? Also: Is email lowercased or format-checked in the User model? Also: Do the model files add a presence or format validation for username? This module has no model validations.

### RULE-007: Comment creation reject path
**Category:** Validation
**Priority:** P1
**Source:** `app/controllers/comments_controller.rb:11-15`
**Anchor:** CommentsController.create
**Plain English:** A valid comment is saved and returned with status 201. An invalid one returns its validation errors with status 422.
**Specification:**
  Given A request to comment on an article
  When  The comment is saved
  Then  Success returns the comment JSON with 201 and a location. Failure returns errors with 422.
**Parameters:** successStatus: 201; failureStatus: 422
**Edge cases handled:** Only body is permitted from the request params
**Confidence:** Medium — The location is given as the comment record, which needs a comment route. Does that route exist? If not, would a successful create raise an error?

### RULE-008: Article must exist for comment actions
**Category:** Validation
**Priority:** P1
**Source:** `app/controllers/comments_controller.rb:24-26`
**Anchor:** CommentsController.set_article!
**Plain English:** Listing, creating and deleting comments all need a valid article slug.
**Specification:**
  Given A comment request with an article_slug
  When  No article has that slug
  Then  find_by_slug! raises a not-found error, which normally maps to 404 depending on the app's handling
**Confidence:** Medium — How does ApplicationController handle RecordNotFound? Is it a 404?

### RULE-009: Article requires title, description, body
**Category:** Validation
**Priority:** P1
**Source:** `app/models/article.rb:4-4`
**Anchor:** Article
**Plain English:** An article cannot be saved unless it has a title, description and body.
**Specification:**
  Given An article being created or updated
  When  title, description or body is blank
  Then  Save fails and the controller returns the errors with HTTP 422
**Edge cases handled:** Applies on create and update
**Confidence:** High

### RULE-010: Article title unique on create
**Category:** Validation
**Priority:** P1
**Source:** `app/models/article.rb:5-5`
**Anchor:** Article
**Plain English:** A new article's title must not match an existing article's title.
**Specification:**
  Given A new article
  When  its title equals another article's title
  Then  Creation is rejected with 422 and errors
**Edge cases handled:** Uniqueness is only checked on create, so an update can rename an article to a duplicate title and the slug then collides
**Suspected defect:** Update can produce duplicate titles and duplicate slugs. The slug index is not unique, and lookup by slug returns only one of them.
**Confidence:** Medium — Should renaming an article to an existing title be rejected? Should slugs be unique?

### RULE-011: Articles have no required title, slug or body at the DB level
**Category:** Validation
**Priority:** P1
**Source:** `db/schema.rb:14-24`
**Anchor:** create_table articles
**Plain English:** The database does not require article title, slug, description or body, and the slug is indexed but not unique.
**Specification:**
  Given An article is saved
  When  Slug or title is null or duplicated
  Then  The database accepts it
  And   Any uniqueness or presence must come from the model or controller.
**Parameters:** slug index non-unique
**Edge cases handled:** Slug is the public lookup key in routes (:slug), so duplicate slugs make lookups ambiguous.
**Suspected defect:** Slug is the route identifier but has no unique constraint.
**Confidence:** Medium — Does the Article model guarantee slug uniqueness and presence?

### RULE-012: Tag names are unique
**Category:** Validation
**Priority:** P1
**Source:** `db/schema.rb:59-59`
**Anchor:** create_table tags
**Plain English:** Each tag name exists once.
**Specification:**
  Given A tag exists
  When  A duplicate name is inserted
  Then  The database rejects it
**Parameters:** unique index index_tags_on_name
**Edge cases handled:** Null names are allowed.
**Confidence:** High

### RULE-013: Articles, comments and the users who own them are required and enforced
**Category:** Validation
**Priority:** P1
**Source:** `db/schema.rb:74-76`
**Also cited:** db/migrate/20230106035813_create_comments.rb:5-6
**Anchor:** schema foreign keys
**Plain English:** Every article has an existing author, and every comment has an existing article and author.
**Specification:**
  Given An article or comment is created
  When  Its user_id or article_id points to no row
  Then  The database rejects the write (foreign key violation, NOT NULL on the id columns)
  And   Deleting a user or article that still has dependents is blocked unless the model cascades. No on_delete option is set.
**Parameters:** NOT NULL on articles.user_id, comments.article_id, comments.user_id
**Edge cases handled:** There are no foreign keys on articles_tags, articles_users or followers, so orphan rows are possible.
**Confidence:** High

### RULE-014: User and follower schema constraints
**Category:** Validation
**Priority:** P2
**Source:** `db/migrate/20221220075745_create_users.rb:3-16`
**Anchor:** CreateUsers.change
**Plain English:** Users have unique username and email at the database level. Image and bio are optional.
**Specification:**
  Given The users table
  When  Rows are inserted
  Then  Duplicates of username or email are rejected by the unique indexes; image and bio may be null
**Parameters:** Columns: username, email, password_digest, image, bio, timestamps. Username and email are nullable at the DB level.
**Edge cases handled:** The followers join table (20230103085447 migration, lines 3-11) has nullable follower_id and following_id, indexes on each, and no unique pair constraint.
**Confidence:** High

## Lifecycle

### RULE-015: Article belongs to an author
**Category:** Lifecycle
**Priority:** P0
**Source:** `app/controllers/articles_controller.rb:25-35`
**Anchor:** ArticlesController#create
**Plain English:** An article is created under the current user as its author, and its tags are then attached.
**Specification:**
  Given An authenticated user submits an article
  When  the article is valid
  Then  It is saved with user = current user, then tags are synced and the article is returned
  And   If invalid, errors are returned with 422
**Parameters:** user_id: NOT NULL with foreign key (migration 20230104113934_create_articles.rb:8)
**Edge cases handled:** tagList is excluded from the attributes and handled separately; Article is saved before tags sync, so there is no transaction; A missing tagList makes sync_tags raise on nil
**Suspected defect:** A request without tagList raises NoMethodError on nil.each after the article is already saved.
**Confidence:** Medium — Is tagList required? Should tag sync and article save be atomic?

### RULE-016: Update own profile
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/controllers/users_controller.rb:18-24`
**Anchor:** UsersController#custom_update
**Plain English:** A logged-in user can change their own username, email, password, image and bio.
**Specification:**
  Given An authenticated user and a user payload
  When  Update validation passes
  Then  Respond 200 with the updated user; else 422 with the errors
**Edge cases handled:** Only the current user can be updated (no id parameter)
**Suspected defect:** See the password presence validation on every save. The error body has no 'errors' wrapper, unlike create.
**Confidence:** Medium — Is it intended that a password must be sent on every update?

### RULE-017: Tags are find-or-create and attached
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/article.rb:16-22`
**Anchor:** Article#sync_tags
**Plain English:** Each tag name in the list is reused if it exists or created if not, then attached to the article.
**Specification:**
  Given A list of tag names
  When  sync_tags runs
  Then  Tag.find_or_create_by(name) is appended to the article's tags
**Parameters:** tags.name: unique index (20230105013511_create_tags.rb:9)
**Edge cases handled:** Duplicate names in the list may attach the same tag twice, because the join table has no unique constraint; Tags are never removed or replaced on update (update ignores the tag list); Tags are never deleted
**Confidence:** Medium — Should updating an article replace its tags? Should orphan tags be cleaned up?

### RULE-018: Favorite an article idempotently
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/article.rb:24-26`
**Anchor:** Article#favorite
**Plain English:** A user can favorite an article once, and repeats do nothing.
**Specification:**
  Given A current user and an article
  When  favorite is called
  Then  The user is added to the article's favoriting users unless already included
  And   The article is returned
**Edge cases handled:** Any authenticated user can favorite, including the author
**Confidence:** High

### RULE-019: Unfavorite an article
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/article.rb:28-30`
**Anchor:** Article#unfavorite
**Plain English:** A user can remove their favorite from an article.
**Specification:**
  Given An article
  When  unfavorite is called
  Then  The user is removed from the article's users
**Edge cases handled:** Unfavoriting an article never favorited is harmless
**Confidence:** High

### RULE-020: Cascade deletion of user content
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/user.rb:22-23`
**Anchor:** User
**Plain English:** Deleting a user also deletes their articles and comments.
**Specification:**
  Given A user is destroyed
  When  Destroy runs
  Then  Their articles and comments are destroyed
**Edge cases handled:** Follower join rows are removed by the habtm association. No delete-user endpoint exists in the files read.
**Confidence:** Medium — How are users retired? No delete endpoint exists in the files I read.

### RULE-021: Follow a user
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/user.rb:29-31`
**Anchor:** User#follow
**Plain English:** A user can follow another user once; repeat follows do nothing.
**Specification:**
  Given Current user and target user
  When  Follow is called
  Then  Add the target to following unless already present; the response shows following status
**Edge cases handled:** Idempotent. There is no guard against following oneself. The DB has no unique index on the pair and both columns are nullable.
**Suspected defect:** No self-follow guard. A race can create duplicate rows.
**Confidence:** Medium — Should self-follow be blocked?

### RULE-022: Unfollow a user
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/user.rb:33-35`
**Anchor:** User#unfollow
**Plain English:** A user can stop following another user.
**Specification:**
  Given Current user and target user
  When  Unfollow is called
  Then  Remove the follow link; no error if it did not exist
**Edge cases handled:** Idempotent
**Confidence:** High

### RULE-023: Favorites are a join table with no uniqueness
**Category:** Lifecycle
**Priority:** P1
**Source:** `db/schema.rb:32-36`
**Anchor:** create_table articles_users
**Plain English:** A user favorites an article by adding a row linking them. Unfavoriting removes the row.
**Specification:**
  Given A user favorites an article
  When  The same pair is inserted again
  Then  The index is non-unique, so the database allows a duplicate
**Parameters:** index [article_id, user_id], not unique
**Edge cases handled:** The same pair can be inserted twice unless the controller prevents it.
**Suspected defect:** The favorite pair index is not unique, so double favorites are possible.
**Confidence:** Medium — Does the controller prevent duplicate favorites?

### RULE-024: Follow relationship record
**Category:** Lifecycle
**Priority:** P1
**Source:** `db/schema.rb:48-53`
**Anchor:** create_table followers
**Plain English:** Following creates a row linking a follower to the followed user. Unfollowing removes it.
**Specification:**
  Given A user follows another
  When  The follow is saved
  Then  A followers row is created with follower_id and following_id
**Parameters:** nullable ids, non-unique indexes
**Edge cases handled:** There is no constraint against duplicate follows, null ids or self-follow.
**Suspected defect:** Follow rows have no NOT NULL or uniqueness constraint.
**Confidence:** Medium — Does the model or controller block duplicate follows and self-follows?

### RULE-025: Comment record lifecycle and timestamps
**Category:** Lifecycle
**Priority:** P2
**Source:** `db/migrate/20230106035813_create_comments.rb:3-8`
**Anchor:** CreateComments.change
**Plain English:** A comment has a body, an article, an author and created/updated timestamps. It has no status field, and it is created once and removed by hard delete.
**Specification:**
  Given A comment is stored
  When  It is created, or modified later
  Then  created_at and updated_at are set automatically. No states or soft delete exist.
**Parameters:** timestamps: created_at, updated_at
**Edge cases handled:** No update action exists in the controller, so a comment cannot be edited; Deleting an article or user with comments is blocked by the foreign keys unless dependent handling exists elsewhere
**Confidence:** Medium — What should happen to comments when their article or user is deleted? The files read show no dependent option.

### RULE-026: Seed demo users
**Category:** Lifecycle
**Priority:** P2
**Source:** `db/seeds.rb:1-5`
**Plain English:** Seeding creates three demo users that share one fixed password.
**Specification:**
  Given db:seed is run
  When  The seed file executes
  Then  John, Steve and Jenna are created with the password 'se****'
**Parameters:** password se**** (hardcoded, same for all three)
**Edge cases handled:** User.create with an array doesn't raise on validation failure, so rerunning on an existing database silently skips duplicates.
**Suspected defect:** A hardcoded shared password should not be used outside development.
**Confidence:** High

## Policy

### RULE-027: Only the owner can delete an article
**Category:** Policy
**Priority:** P0
**Source:** `app/controllers/articles_controller.rb:49-55`
**Anchor:** ArticlesController#destroy
**Plain English:** Only the author may delete an article, and deletion is permanent.
**Specification:**
  Given An authenticated user deletes an article
  When  not the owner
  Then  render_unauthorized
  And   Otherwise the article is destroyed
**Edge cases handled:** has_many :comments has no dependent option, and comments have a foreign key in some schemas, so deletion may fail or orphan comments; Join rows for tags and favorites are removed by HABTM
**Suspected defect:** No dependent handling for comments.
**Confidence:** Medium — What should happen to comments when an article is deleted?

### RULE-028: Only the author can delete a comment
**Category:** Policy
**Priority:** P0
**Source:** `app/controllers/comments_controller.rb:19-19`
**Anchor:** CommentsController.destroy
**Plain English:** Users can delete only their own comments. The delete is permanent.
**Specification:**
  Given A logged-in user requests deletion of a comment id
  When  The comment is in the user's own comments
  Then  The comment is destroyed (hard delete, no status or soft-delete flag)
  And   If the id is not among the user's comments, destroy on the association raises RecordNotFound, so other users' comments are not deleted
**Edge cases handled:** The comment's article is not checked against the slug in the URL. A user's comment on any article can be deleted through any article's URL.; No explicit response body is rendered
**Suspected defect:** The article loaded by set_article! is not used to scope the delete, so the slug in the URL does not constrain which comment is removed.
**Confidence:** Medium — Should delete be limited to comments on the article in the URL? What response status should delete return?

### RULE-029: Passwords stored only as a digest
**Category:** Policy
**Priority:** P0
**Source:** `db/schema.rb:65-65`
**Anchor:** create_table users
**Plain English:** Only a password digest is stored, never the plain password.
**Specification:**
  Given A user registers
  When  The record is persisted
  Then  Only password_digest is saved
**Parameters:** password_digest string
**Edge cases handled:** The seeds pass a password attribute, which implies has_secure_password in the User model. That model is outside this module.
**Confidence:** Medium — Does User use has_secure_password, and what are the minimum password rules?

### RULE-030: Resource ownership check
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/application_controller.rb:20-22`
**Anchor:** ApplicationController.owner?
**Plain English:** A user owns a record when its user_id equals their id.
**Specification:**
  Given A model with user_id
  When  owner? is called
  Then  Returns true only if user_id matches the current user's id
**Edge cases handled:** 
**Confidence:** High

### RULE-031: Feed of followed users' articles
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/articles_controller.rb:15-19`
**Anchor:** ArticlesController#feed
**Plain English:** The feed shows articles by users related to the current user via 'followers', newest first.
**Specification:**
  Given An authenticated user
  When  they request the feed
  Then  Articles whose user is in @current_user.followers are returned, newest first
**Edge cases handled:** No pagination
**Suspected defect:** It uses followers, not followed users, so it may show articles from people who follow the user instead of those the user follows.
**Confidence:** Low — Does the followers association hold the users the current user follows, or the users who follow them?

### RULE-032: Only the owner can update an article
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/articles_controller.rb:37-47`
**Anchor:** ArticlesController#update
**Plain English:** Only the article's author may edit it.
**Specification:**
  Given An authenticated user updates an article
  When  owner?(article) is false
  Then  render_unauthorized is returned
  And   Otherwise the article is updated and returned, or 422 with errors if invalid
**Edge cases handled:** A missing article gives nil, so owner? and the update fail with a server error rather than a 404; article_params permits tagList, but update passes it directly to update and may raise
**Suspected defect:** update uses article_params including tagList without excepting it, which likely raises an unknown attribute error when tagList is sent. An unknown slug gives nil and a 500.
**Confidence:** Medium — P0 demoted by the panel: I re-derived the behavior from the code and the rule states it correctly. 'update' (articles_controller.rb:37-47) calls 'owner?(@article)', which is 'model.user_id == @current_user.id' (application_controller.rb:20). If that is false, it renders 'render_unauthorized', which returns 401 with '{errors:'Unauthorized'}'. If the owner check passes, '@article.update(article_par…

### RULE-033: Article listing, newest first, with filters
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/articles_controller.rb:4-13`
**Anchor:** ArticlesController#index
**Plain English:** Articles are listed newest first and can be filtered by tag, author or favoriting user. Paging applies only when both offset and limit are supplied.
**Specification:**
  Given A list request
  When  params are present
  Then  Order is created_at desc. offset/limit apply only if both are present. Filters apply for tag, author and favorited.
  And   articlesCount is @articles.count
**Parameters:** order: created_at DESC
**Edge cases handled:** Offset or limit alone is ignored; The list is rendered with plain @articles, not as_json with the author, favorites or tags
**Suspected defect:** The tag filter scope is misspelled 'fitler_by_tag', consistently in both places, so it works. articlesCount is computed after offset/limit, so it is not the total.
**Confidence:** Medium — Should articlesCount be the total across all pages?

### RULE-034: Article lookup by slug
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/articles_controller.rb:71-73`
**Anchor:** ArticlesController#set_article!
**Plain English:** Articles are addressed by slug for show, update, delete, favorite and unfavorite.
**Specification:**
  Given A slug param
  When  one of those actions runs
  Then  The first article with that slug is loaded
**Edge cases handled:** No not-found handling: unknown slugs leave @article nil, despite the bang name
**Suspected defect:** Unknown slugs cause a NoMethodError (500), not a 404.
**Confidence:** Medium — Should unknown slugs return 404?

### RULE-035: Comment listing is unscoped
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/comments_controller.rb:4-6`
**Anchor:** CommentsController.index
**Plain English:** The comment list returns every comment in the system, not just those for the requested article.
**Specification:**
  Given A request to list comments for an article
  When  Index is called
  Then  All comments are returned under the key comments, without the article filter
**Edge cases handled:** The model's as_json override takes the current_user as a second argument, but this render does not pass it, so author and following are not added per comment
**Suspected defect:** Comment.all ignores @article, so comments from other articles are exposed. The code never uses the article it loaded.
**Confidence:** High

### RULE-036: Comment authorship stamped from the current user
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/comments_controller.rb:9-9`
**Anchor:** CommentsController.create
**Plain English:** The author of a new comment is always the logged-in user. The article comes from the slug in the URL. Clients cannot choose the author.
**Specification:**
  Given A request to create a comment
  When  The comment is built
  Then  user_id is set to the current user's id and the comment is attached to the article found by slug
**Parameters:** permittedParams: body
**Edge cases handled:** user_id from the client is ignored because only body is permitted
**Confidence:** Medium — Is authentication enforced for create in ApplicationController? If @current_user is nil, this line raises an error instead of returning 401.

### RULE-037: Profile lookup and follow endpoints
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/profiles_controller.rb:2-19`
**Anchor:** ProfilesController
**Plain English:** Viewing a profile is public. Following and unfollowing require login, and the response shows the profile with the caller's follow status.
**Specification:**
  Given A username in the URL
  When  show, follow or unfollow is called
  Then  Return username, bio, image and following. show always returns following=false, even for an authenticated follower. follow and unfollow return the actual state after the change.
**Edge cases handled:** The profile show endpoint skips authentication, so there is no current user to compute follow status.
**Suspected defect:** If the username does not exist, @user is nil. show raises NoMethodError (500) rather than 404. follow would call following.include?(nil) and then add nil, which probably fails. Because before_action set_user_by_params runs for all actions, the lookup happens before the auth check only if declared earlier, but the auth check is declared first in the parent.
**Confidence:** Medium — Should show report the real following status when a valid token is supplied?

### RULE-038: Unauthenticated sign-up
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/users_controller.rb:2-16`
**Anchor:** UsersController.create
**Plain English:** Anyone can register without a token. Registration creates a user and returns it with 201.
**Specification:**
  Given A user payload
  When  Validation passes
  Then  Create the user and respond 201 with the user as JSON (root key, public fields only); on failure respond 422 with {errors}
**Parameters:** Permitted fields: username, email, password, image, bio
**Edge cases handled:** A missing :user key raises ParameterMissing (400 by default). The response includes a location header for the new user.
**Suspected defect:** No token is returned on registration, so the client must log in separately.
**Confidence:** Medium — P0 demoted by the panel: Open registration is a product and onboarding choice. The response shape and the missing token on sign-up are API convenience, not a compliance or financial control.. Confirm the priority with an SME.

### RULE-039: Public user serialization
**Category:** Policy
**Priority:** P1
**Source:** `app/models/user.rb:37-39`
**Anchor:** User#as_json
**Plain English:** Only email, username, bio and image are ever serialized, so the password digest and ids are hidden.
**Specification:**
  Given A user serialized to JSON
  When  as_json is called
  Then  Only email, username, bio and image are output
**Edge cases handled:** 
**Confidence:** High

### RULE-040: Unscoped duplicate resource routes
**Category:** Policy
**Priority:** P1
**Source:** `config/routes.rb:2-4`
**Anchor:** Rails.application.routes.draw
**Plain English:** Comments, tags and articles also have full CRUD routes outside /api, which exposes more actions than the API scope.
**Specification:**
  Given A client calls /comments, /tags or /articles
  When  The path matches
  Then  Full CRUD actions are routed to the controllers
**Parameters:** resources with no only: restriction
**Edge cases handled:** These resources include update and destroy for tags and comments, which the API scope does not expose.
**Suspected defect:** Unrestricted top-level resource routes may expose unintended actions (tag and comment management) and use id rather than slug.
**Confidence:** Medium — Are the top-level routes intentional or leftover scaffolding?

### RULE-041: API routes and auth surface
**Category:** Policy
**Priority:** P1
**Source:** `config/routes.rb:5-26`
**Anchor:** Rails.application.routes.draw
**Plain English:** Under /api, the app exposes login, user registration and lookup, current-user get/update, article CRUD by slug, favorite/unfavorite, a feed, comments, profiles with follow/unfollow, and tags listing.
**Specification:**
  Given A client calls /api
  When  The path matches a route
  Then  It is dispatched to the listed controller action
  And   Routes show no authentication rule. Any login requirement is in controllers, not visible here.
**Parameters:** users only show and create; comments only index, create, destroy; tags only index
**Edge cases handled:** There is no update or destroy route for users. Comments can be created and deleted but not edited under the API scope.
**Confidence:** Medium — Which of these endpoints require authentication, and who may delete a comment or article?

### RULE-042: Tag list is public
**Category:** Policy
**Priority:** P2
**Source:** `app/controllers/tags_controller.rb:2-6`
**Anchor:** TagsController
**Plain English:** Anyone can list all tag names without authenticating.
**Specification:**
  Given Any request
  When  GET tags
  Then  Returns the names of all tags
**Edge cases handled:** Skips authorize_request
**Confidence:** High

### RULE-043: Current user view
**Category:** Policy
**Priority:** P2
**Source:** `app/controllers/users_controller.rb:4-6`
**Anchor:** UsersController#current
**Plain English:** An authenticated user can fetch their own profile.
**Specification:**
  Given A valid token
  When  The current-user endpoint is called
  Then  Return email, username, bio and image
**Edge cases handled:** 
**Confidence:** High

### RULE-044: Application models share one abstract base
**Category:** Policy
**Priority:** P2
**Source:** `app/models/application_record.rb:1-3`
**Anchor:** ApplicationRecord
**Plain English:** All models inherit from an abstract base class and contain no rules of their own.
**Specification:**
  Given A model extends ApplicationRecord
  When  It is loaded
  Then  It inherits ActiveRecord behavior
**Parameters:** primary_abstract_class
**Edge cases handled:** 
**Confidence:** High

### RULE-045: Comment JSON hides ids and adds author and following flag
**Category:** Policy
**Priority:** P2
**Source:** `app/models/comment.rb:7-12`
**Anchor:** Comment.as_json
**Plain English:** A comment is shown without its id or user_id, and with the author and whether the viewer follows the author.
**Specification:**
  Given A comment is serialized with a current user
  When  as_json is called
  Then  id and user_id are excluded. author is the comment's user. following is true if the author's following list includes the current user.
**Parameters:** excludedFields: id, user_id
**Edge cases handled:** With a nil current_user, following is true only if the following list contains nil, so it is effectively false
**Suspected defect:** following checks whether the author follows the viewer (user.following.include? current_user). Normally it should check whether the viewer follows the author.
**Confidence:** Medium — Is the following flag meant to show whether the viewer follows the author? If so, the direction looks reversed.

### RULE-046: Article-tag association has a malformed index
**Category:** Policy
**Priority:** P2
**Source:** `db/schema.rb:26-30`
**Anchor:** create_table articles_tags
**Plain English:** Articles link to tags through a join table. Its index is declared on string literals rather than on the columns.
**Specification:**
  Given A join row is inserted
  When  The index is evaluated
  Then  It does not index or constrain article_id or tag_id
**Parameters:** index expression ":article_id,", ":tag_id"
**Edge cases handled:** Duplicate article-tag pairs are not prevented.
**Suspected defect:** The index was created with a quoted expression, so it is effectively useless.
**Confidence:** High

## Rules requiring SME confirmation

- **RULE-002** (Medium): Should old slugs keep working after a title change? Should slug collisions be prevented?
- **RULE-004** (Medium): Is a missing Authorization header meant to always return 401? The code passes nil to JWT.decode and relies on the JWT library to raise a decode error.
- **RULE-006** (Medium): Should email be validated for format and compared case-insensitively? Also: Is email lowercased or format-checked in the User model? Also: Do the model files add a presence or format validation for username? This module has no model validations.
- **RULE-007** (Medium): The location is given as the comment record, which needs a comment route. Does that route exist? If not, would a successful create raise an error?
- **RULE-008** (Medium): How does ApplicationController handle RecordNotFound? Is it a 404?
- **RULE-010** (Medium): Should renaming an article to an existing title be rejected? Should slugs be unique?
- **RULE-011** (Medium): Does the Article model guarantee slug uniqueness and presence?
- **RULE-015** (Medium): Is tagList required? Should tag sync and article save be atomic?
- **RULE-016** (Medium): Is it intended that a password must be sent on every update?
- **RULE-017** (Medium): Should updating an article replace its tags? Should orphan tags be cleaned up?
- **RULE-020** (Medium): How are users retired? No delete endpoint exists in the files I read.
- **RULE-021** (Medium): Should self-follow be blocked?
- **RULE-023** (Medium): Does the controller prevent duplicate favorites?
- **RULE-024** (Medium): Does the model or controller block duplicate follows and self-follows?
- **RULE-025** (Medium): What should happen to comments when their article or user is deleted? The files read show no dependent option.
- **RULE-027** (Medium): What should happen to comments when an article is deleted?
- **RULE-028** (Medium): Should delete be limited to comments on the article in the URL? What response status should delete return?
- **RULE-029** (Medium): Does User use has_secure_password, and what are the minimum password rules?
- **RULE-031** (Low): Does the followers association hold the users the current user follows, or the users who follow them?
- **RULE-032** (Medium): P0 demoted by the panel: I re-derived the behavior from the code and the rule states it correctly. 'update' (articles_controller.rb:37-47) calls 'owner?(@article)', which is 'model.user_id == @current_user.id' (application_controller.rb:20). If that is false, it renders 'render_unauthorized', which returns 401 with '{errors:'Unauthorized'}'. If the owner check passes, '@article.update(article_par…
- **RULE-033** (Medium): Should articlesCount be the total across all pages?
- **RULE-034** (Medium): Should unknown slugs return 404?
- **RULE-036** (Medium): Is authentication enforced for create in ApplicationController? If @current_user is nil, this line raises an error instead of returning 401.
- **RULE-037** (Medium): Should show report the real following status when a valid token is supplied?
- **RULE-038** (Medium): P0 demoted by the panel: Open registration is a product and onboarding choice. The response shape and the missing token on sign-up are API convenience, not a compliance or financial control.. Confirm the priority with an SME.
- **RULE-040** (Medium): Are the top-level routes intentional or leftover scaffolding?
- **RULE-041** (Medium): Which of these endpoints require authentication, and who may delete a comment or article?
- **RULE-045** (Medium): Is the following flag meant to show whether the viewer follows the author? If so, the direction looks reversed.

## Rules folded into another

These rules described the same behavior as another rule in a different place, so they were merged into it (the kept rule lists their locations under the citation):

- Email must be unique (db/schema.rb:70-70) into User required fields and uniqueness
- Username must be unique (db/schema.rb:71-71) into User required fields and uniqueness
- Comment must belong to a user and an article (db/migrate/20230106035813_create_comments.rb:5-6) into Articles, comments and the users who own them are required and enforced

## Coverage gaps

These parts were NOT fully mined:

- **1 candidate rules no referee judged:** Record timestamps are always set (db/schema.rb:20-21)
