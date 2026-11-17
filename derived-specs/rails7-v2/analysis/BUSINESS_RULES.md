# Business Rules — ruby-on-rails-realworld-example-app

At extraction: 61 confirmed rules (12 P0); later stages may add or correct rules below. Each citation was checked by a second agent that read the cited lines; 1 candidate rules were refuted and left out.

| ID | Name | Category | Priority | Source | Confidence |
|---|---|---|---|---|---|
| RULE-001 | Slug derived from title | Calculation | P1 | `app/models/article.rb:43-45` | High |
| RULE-002 | Article JSON representation with favorites | Calculation | P2 | `app/models/article.rb:32-39` | High |
| RULE-003 | Comment JSON with author following flag | Calculation | P2 | `app/models/comment.rb:7-12` | Medium |
| RULE-004 | Only author may update article | Validation | P0 | `app/controllers/articles_controller.rb:37-47` | Medium |
| RULE-005 | Login with email and password | Validation | P0 | `app/controllers/authentication_controller.rb:4-13` | Medium |
| RULE-006 | Token verification on decode | Validation | P0 | `app/controllers/concerns/json_web_token.rb:13-16` | Medium |
| RULE-007 | User required fields | Validation | P0 | `app/models/user.rb:6-7` | Medium |
| RULE-008 | Unique username | Validation | P0 | `db/migrate/20221220075745_create_users.rb:13-13` | Medium |
| RULE-009 | Unique email | Validation | P0 | `db/migrate/20221220075745_create_users.rb:14-14` | Medium |
| RULE-010 | Article belongs to a required author | Validation | P0 | `db/migrate/20230104113934_create_articles.rb:8-8` | Medium |
| RULE-011 | Referential integrity for articles and comments | Validation | P0 | `db/schema.rb:74-76` | High |
| RULE-012 | Ownership check helper | Validation | P1 | `app/controllers/application_controller.rb:20-22` | High |
| RULE-013 | Article required fields | Validation | P1 | `app/models/article.rb:4-4` | High |
| RULE-014 | Article title unique on creation | Validation | P1 | `app/models/article.rb:5-5` | Medium |
| RULE-015 | Comment body required on create | Validation | P1 | `app/models/comment.rb:2-2` | High |
| RULE-016 | User email and username unique on create | Validation | P1 | `app/models/user.rb:8-8` | High |
| RULE-017 | Unique tag name | Validation | P1 | `db/migrate/20230105013511_create_tags.rb:9-9` | Medium |
| RULE-018 | Comment requires an article and an author | Validation | P1 | `db/migrate/20230106035813_create_comments.rb:5-6` | Medium |
| RULE-019 | Only author may delete article | Lifecycle | P0 | `app/controllers/articles_controller.rb:49-55` | Medium |
| RULE-020 | User deletion cascades | Lifecycle | P0 | `app/models/user.rb:22-23` | Medium |
| RULE-021 | Create article with tags | Lifecycle | P1 | `app/controllers/articles_controller.rb:25-35` | High |
| RULE-022 | Favorite and unfavorite article | Lifecycle | P1 | `app/controllers/articles_controller.rb:57-67` | Medium |
| RULE-023 | Comment deletion limited to own comments | Lifecycle | P1 | `app/controllers/comments_controller.rb:18-20` | Medium |
| RULE-024 | Comment creation attributed to current user | Lifecycle | P1 | `app/controllers/comments_controller.rb:8-16` | High |
| RULE-025 | Profile view, follow and unfollow | Lifecycle | P1 | `app/controllers/profiles_controller.rb:5-19` | Medium |
| RULE-026 | Current user view and self-update | Lifecycle | P1 | `app/controllers/users_controller.rb:4-24` | High |
| RULE-027 | User registration | Lifecycle | P1 | `app/controllers/users_controller.rb:8-16` | High |
| RULE-028 | Tag sync by find-or-create | Lifecycle | P1 | `app/models/article.rb:16-22` | Medium |
| RULE-029 | Favorite article idempotent | Lifecycle | P1 | `app/models/article.rb:24-26` | High |
| RULE-030 | Unfavorite article | Lifecycle | P1 | `app/models/article.rb:28-30` | High |
| RULE-031 | Comment belongs to user and article | Lifecycle | P1 | `app/models/comment.rb:4-5` | Medium |
| RULE-032 | Follow user idempotent | Lifecycle | P1 | `app/models/user.rb:29-31` | High |
| RULE-033 | Unfollow user | Lifecycle | P1 | `app/models/user.rb:33-35` | High |
| RULE-034 | Article favorite and unfavorite | Lifecycle | P1 | `config/routes.rb:11-12` | Medium |
| RULE-035 | Profile view and follow/unfollow | Lifecycle | P1 | `config/routes.rb:19-23` | High |
| RULE-036 | Follow relationship record | Lifecycle | P1 | `db/migrate/20230103085447_create_join_table_followers.rb:3-11` | Medium |
| RULE-037 | Article-tag association | Lifecycle | P1 | `db/migrate/20230105020019_create_join_table_articles_tags.rb:3-5` | Medium |
| RULE-038 | Article favorites (article-user association) | Lifecycle | P1 | `db/migrate/20230105054435_create_join_table_articles_users.rb:3-5` | Low |
| RULE-039 | Cascading deletion is not defined for users and articles | Lifecycle | P1 | `db/schema.rb:74-76` | Medium |
| RULE-040 | Record creation and update timestamps | Lifecycle | P2 | `db/schema.rb:20-21` | High |
| RULE-041 | Seed demo users | Lifecycle | P2 | `db/seeds.rb:1-5` | High |
| RULE-042 | Bearer token required for protected endpoints | Policy | P0 | `app/controllers/application_controller.rb:4-18` | Medium |
| RULE-043 | Password stored as a digest | Policy | P0 | `db/migrate/20221220075745_create_users.rb:6-6` | Medium |
| RULE-044 | Feed of followed users' articles | Policy | P1 | `app/controllers/articles_controller.rb:15-19` | Low |
| RULE-045 | Public article listing with filters and pagination | Policy | P1 | `app/controllers/articles_controller.rb:4-13` | Medium |
| RULE-046 | Comment listing returns all comments | Policy | P1 | `app/controllers/comments_controller.rb:4-6` | High |
| RULE-047 | Token signing with the application secret | Policy | P1 | `app/controllers/concerns/json_web_token.rb:6-10` | Medium |
| RULE-048 | Token lifetime of 48 hours | Policy | P1 | `app/controllers/concerns/json_web_token.rb:8-9` | High |
| RULE-049 | Public endpoints exempt from authentication | Policy | P1 | `app/controllers/tags_controller.rb:2-6` | High |
| RULE-050 | User JSON exposes only public profile fields | Policy | P1 | `app/models/user.rb:37-39` | High |
| RULE-051 | Slug-keyed articles with nested comments and feed | Policy | P1 | `config/routes.rb:14-17` | High |
| RULE-052 | Public unscoped CRUD exposure for comments, tags, articles | Policy | P1 | `config/routes.rb:2-4` | Medium |
| RULE-053 | Login endpoint | Policy | P1 | `config/routes.rb:6-6` | High |
| RULE-054 | User registration and profile lookup; only show and create | Policy | P1 | `config/routes.rb:7-7` | High |
| RULE-055 | Current user read and update | Policy | P1 | `config/routes.rb:8-9` | High |
| RULE-056 | Article slug lookup index (not unique) | Policy | P1 | `db/migrate/20230104113934_create_articles.rb:13-13` | Medium |
| RULE-057 | Article lookup by slug | Policy | P2 | `app/controllers/articles_controller.rb:71-73` | Medium |
| RULE-058 | Article filter scopes | Policy | P2 | `app/models/article.rb:12-14` | High |
| RULE-059 | Follow check | Policy | P2 | `app/models/user.rb:25-27` | High |
| RULE-060 | Tag listing | Policy | P2 | `config/routes.rb:25-25` | High |
| RULE-061 | Optional profile image and bio | Policy | P2 | `db/migrate/20221220075745_create_users.rb:15-16` | High |

## Calculation

### RULE-001: Slug derived from title
**Category:** Calculation
**Priority:** P1
**Source:** `app/models/article.rb:43-45`
**Anchor:** Article#generate_slug
**Plain English:** The article's URL slug is the parameterized title, regenerated on every save.
**Specification:**
  Given An article is about to be saved (create or update)
  When  before_save runs
  Then  slug = title.parameterize (lowercase, non-alphanumerics replaced by hyphens)
**Parameters:** callback: before_save, line 2
**Suspected defect:** Renaming an article changes its slug, which breaks existing links. Slug uniqueness is not enforced.
**Confidence:** High

### RULE-002: Article JSON representation with favorites
**Category:** Calculation
**Priority:** P2
**Source:** `app/models/article.rb:32-39`
**Anchor:** Article#as_json
**Plain English:** An article is shown with its author, favorited flag, favorites count and tag names, without the internal ids.
**Specification:**
  Given An article and an optional current user
  When  it is serialized
  Then  favorited = users.include?(current_user); favoritesCount = users.count; tagList = tag names; id and user_id are excluded
**Parameters:** excluded: id, user_id
**Edge cases handled:** A nil current_user gives favorited false.
**Confidence:** High

### RULE-003: Comment JSON with author following flag
**Category:** Calculation
**Priority:** P2
**Source:** `app/models/comment.rb:7-12`
**Anchor:** Comment#as_json
**Plain English:** A comment is shown with its author and whether the author follows the current user.
**Specification:**
  Given A comment and a current user
  When  it is serialized
  Then  following = user.following.include?(current_user); id and user_id are excluded
**Suspected defect:** The check is reversed. It tests whether the comment author follows the viewer, not whether the viewer follows the author.
**Confidence:** Medium — Should 'following' mean the viewer follows the comment author?

## Validation

### RULE-004: Only author may update article
**Category:** Validation
**Priority:** P0
**Source:** `app/controllers/articles_controller.rb:37-47`
**Anchor:** ArticlesController.update
**Plain English:** Only the article's author can edit it. Invalid edits are rejected with the validation errors.
**Specification:**
  Given An existing article
  When  A user updates it
  Then  A non-owner gets 401 Unauthorized. An owner's update is saved and the article is returned. A failed validation returns 422 with the errors.
**Parameters:** Statuses: 401, 422.
**Edge cases handled:** 
**Suspected defect:** set_article! uses find_by_slug, which returns nil for an unknown slug. The owner? call then raises NoMethodError, giving a 500 instead of 404. Update passes tagList into update, so tags may not be synced on update, or update may raise if tagList is not an attribute.
**Confidence:** Medium — Should an unknown slug return 404? Should updating tagList re-sync tags? Panel questioned fidelity: The core flow matches the code. At lines 38-40 a non-owner gets render_unauthorized, which the rule says is 401 (I didn't open application_controller.rb to confirm the status). At lines 42-43 an owner's update is saved and the article is returned. At lines 44-45 a failed validation returns 422 with…

### RULE-005: Login with email and password
**Category:** Validation
**Priority:** P0
**Source:** `app/controllers/authentication_controller.rb:4-13`
**Anchor:** AuthenticationController.login
**Plain English:** A user logs in with email and password and receives the user data and a signed token.
**Specification:**
  Given An email and password
  When  Login is called
  Then  If the user exists and the password authenticates, a JWT for the user id is returned with 200 along with the user JSON. Otherwise 401 {error:'Unauthorized'}.
**Parameters:** Token payload: user_id. Token lifetime is set inside JsonWebToken, which is out of scope.
**Edge cases handled:** Unknown email and wrong password return the same 401 response. The safe-navigation operator handles a nil user.
**Suspected defect:** The error key is 'error' here but 'errors' elsewhere. The user JSON may include sensitive fields, depending on User#as_json.
**Confidence:** Medium — How long is the token valid, and does User#as_json exclude the password digest?

### RULE-006: Token verification on decode
**Category:** Validation
**Priority:** P0
**Source:** `app/controllers/concerns/json_web_token.rb:13-16`
**Anchor:** JsonWebToken.decode
**Plain English:** A token is accepted only if its signature is valid and it has not expired. Otherwise the JWT library rejects it.
**Specification:**
  Given A token string presented by a client
  When  decode is called
  Then  JWT.decode checks the signature against SECRET_KEY and checks the exp claim. If both pass, the claims are returned as an indifferent-access hash.
  And   On failure the JWT library raises an exception, such as JWT::DecodeError, JWT::VerificationError or JWT::ExpiredSignature. This method does not rescue it, so the caller must handle the rejection.
**Parameters:** Returns only the first element of the decoded result (the payload), dropping the header
**Edge cases handled:** Claims can be read by string or symbol key; No rescue in this module. Rejection depends on the callers, which are not in the files read.
**Confidence:** Medium — Which callers invoke decode, and how do they turn the exceptions into HTTP responses, for example a 401? Panel questioned fidelity: The rule is mostly right but overstates expiry enforcement. Line 14 calls JWT.decode(token, SECRET_KEY) with default verification. That checks the HMAC signature, and it takes the algorithm from the library defaults (the call passes none), so the signature check is r…

### RULE-007: User required fields
**Category:** Validation
**Priority:** P0
**Source:** `app/models/user.rb:6-7`
**Anchor:** User
**Plain English:** A user needs a username, email and password. The password is stored securely.
**Specification:**
  Given A user is being saved
  When  username, email or password is blank
  Then  Validation fails; has_secure_password hashes the password and adds its own checks, including a password confirmation match when one is supplied
**Parameters:** hashing: bcrypt via has_secure_password
**Suspected defect:** validates :password presence applies on every save. Updating a user without the virtual password attribute set fails validation. There is no email format or password length check.
**Confidence:** Medium — Should there be email format and minimum password length rules? How are profile updates done without a password?

### RULE-008: Unique username
**Category:** Validation
**Priority:** P0
**Source:** `db/migrate/20221220075745_create_users.rb:13-13`
**Also cited:** db/schema.rb:71-71
**Anchor:** CreateUsers.change
**Plain English:** No two users can have the same username.
**Specification:**
  Given A user with a given username already exists
  When  Another user is inserted with the same username
  Then  The database rejects the insert with a unique-index violation
**Parameters:** Unique index on users.username. Matching is exact and follows the database's collation. The migration sets no case-insensitivity.
**Edge cases handled:** None handled in this file. NULL usernames are allowed because the column has no NOT NULL constraint.
**Confidence:** Medium — Should usernames be compared case-insensitively? Should a blank or NULL username be rejected? Model-level validations may cover this, but they are outside this module.

### RULE-009: Unique email
**Category:** Validation
**Priority:** P0
**Source:** `db/migrate/20221220075745_create_users.rb:14-14`
**Also cited:** db/schema.rb:70-70
**Anchor:** CreateUsers.change
**Plain English:** No two accounts can share an email address.
**Specification:**
  Given A user with a given email already exists
  When  Another user is inserted with the same email
  Then  The database rejects the insert with a unique-index violation
**Parameters:** Unique index on users.email. No format check and no case normalisation in this file.
**Edge cases handled:** NULL emails are not blocked by the schema.
**Confidence:** Medium — Is email case-insensitive for uniqueness? Is it normalised to lowercase before it is saved?

### RULE-010: Article belongs to a required author
**Category:** Validation
**Priority:** P0
**Source:** `db/migrate/20230104113934_create_articles.rb:8-8`
**Also cited:** db/schema.rb:19-19
**Anchor:** CreateArticles.change
**Plain English:** Every article must have an author who exists as a user.
**Specification:**
  Given An article is created
  When  user_id is NULL or refers to a user that does not exist
  Then  The database rejects the insert with a NOT NULL or foreign-key violation
**Parameters:** articles.user_id is NOT NULL with a foreign key to users.
**Edge cases handled:** A user who still has articles cannot be deleted, because the foreign key has no cascade.
**Confidence:** Medium — Panel questioned fidelity: The main claim is correct. Line 8, 't.belongs_to :user, null: false, foreign_key: true', creates 'articles.user_id' as NOT NULL with a foreign key to 'users'. A NULL or nonexistent user_id is rejected at the database level. The edge case is wrong, though. The foreign key has no 'on_delete' cascade, but 'app/models/user.rb:22' declares 'has_many :articles, dependent: :de…

### RULE-011: Referential integrity for articles and comments
**Category:** Validation
**Priority:** P0
**Source:** `db/schema.rb:74-76`
**Anchor:** module level
**Plain English:** Articles must point to real users, and comments must point to real articles and real users.
**Specification:**
  Given An article or comment references a user or article
  When  The referenced row does not exist, or it is deleted while still referenced
  Then  The database rejects the write or the delete with a foreign key violation
**Parameters:** Foreign keys: articles→users, comments→articles, comments→users. No ON DELETE cascade is defined.
**Edge cases handled:** Nothing is declared for articles_tags, articles_users or followers, so orphan rows are possible there. Deleting an article or user that has comments is blocked unless application code deletes the dep…
**Confidence:** High

### RULE-012: Ownership check helper
**Category:** Validation
**Priority:** P1
**Source:** `app/controllers/application_controller.rb:20-22`
**Anchor:** ApplicationController.owner?
**Plain English:** A record counts as owned by the current user when its user_id equals the current user's id.
**Specification:**
  Given A model with a user_id
  When  owner? is called
  Then  It returns true only if model.user_id equals the current user's id.
**Edge cases handled:** 
**Confidence:** High

### RULE-013: Article required fields
**Category:** Validation
**Priority:** P1
**Source:** `app/models/article.rb:4-4`
**Anchor:** Article
**Plain English:** An article must have a title, description and body.
**Specification:**
  Given An article is being saved
  When  title, description or body is blank
  Then  Validation fails and the record is not saved (errors on the blank field)
**Confidence:** High

### RULE-014: Article title unique on creation
**Category:** Validation
**Priority:** P1
**Source:** `app/models/article.rb:5-5`
**Anchor:** Article
**Plain English:** A new article cannot reuse an existing title.
**Specification:**
  Given A new article
  When  its title equals another article's title
  Then  Create fails validation
**Parameters:** scope: on: :create only
**Edge cases handled:** Uniqueness is not re-checked on update, so a title can be changed to a duplicate.
**Suspected defect:** The slug comes from the title and is regenerated on every save. An update to a duplicate title would give two articles the same slug. The uniqueness check is also case-sensitive by default, so titles that differ only by case or punctuation give the same slug.
**Confidence:** Medium — Should titles and slugs be unique on update too, and should the check be case-insensitive?

### RULE-015: Comment body required on create
**Category:** Validation
**Priority:** P1
**Source:** `app/models/comment.rb:2-2`
**Anchor:** Comment
**Plain English:** A new comment must have a body.
**Specification:**
  Given A new comment
  When  body is blank
  Then  Validation fails
**Parameters:** scope: on: :create
**Edge cases handled:** An update may blank the body.
**Confidence:** High

### RULE-016: User email and username unique on create
**Category:** Validation
**Priority:** P1
**Source:** `app/models/user.rb:8-8`
**Anchor:** User
**Plain English:** Email and username must be unique when registering.
**Specification:**
  Given A new user
  When  the email or username already exists
  Then  Create fails validation
**Parameters:** scope: on: :create
**Suspected defect:** There is no uniqueness check on update. The check is case-sensitive.
**Confidence:** High

### RULE-017: Unique tag name
**Category:** Validation
**Priority:** P1
**Source:** `db/migrate/20230105013511_create_tags.rb:9-9`
**Also cited:** db/schema.rb:59-59
**Anchor:** CreateTags.change
**Plain English:** Each tag name exists only once.
**Specification:**
  Given A tag with a given name exists
  When  Another tag with the same name is inserted
  Then  The database rejects the insert
**Parameters:** Unique index on tags.name.
**Edge cases handled:** A NULL name is allowed. Matching is case-sensitive, depending on the collation.
**Confidence:** Medium — Should tag names be normalised for case?

### RULE-018: Comment requires an article and an author
**Category:** Validation
**Priority:** P1
**Source:** `db/migrate/20230106035813_create_comments.rb:5-6`
**Also cited:** db/schema.rb:40-41
**Anchor:** CreateComments.change
**Plain English:** A comment must belong to an existing article and be written by an existing user.
**Specification:**
  Given A comment is created
  When  article_id or user_id is NULL or refers to a missing row
  Then  The database rejects the insert
**Parameters:** comments.article_id and comments.user_id are NOT NULL with foreign keys. The body is a nullable text column.
**Edge cases handled:** An article or user that has comments cannot be deleted unless the application removes the comments first, because there is no cascade.
**Suspected defect:** The comment body is nullable, so an empty comment is allowed at the database level.
**Confidence:** Medium — P0 demoted by the panel: I re-derived this from the cited lines, and the rule matches them. Lines 5-6 declare 'article' and 'user' with 'belongs_to ... null: false, foreign_key: true'. That creates 'article_id' and 'user_id' columns that are NOT NULL and have foreign keys. The database will therefore reject an insert where either is NULL or points to a missing row. Line 4 is a plain 't.text :body…

## Lifecycle

### RULE-019: Only author may delete article
**Category:** Lifecycle
**Priority:** P0
**Source:** `app/controllers/articles_controller.rb:49-55`
**Anchor:** ArticlesController.destroy
**Plain English:** Only the author can delete an article, and deletion is permanent.
**Specification:**
  Given An existing article
  When  A user deletes it
  Then  A non-owner gets 401. An owner's article is destroyed.
**Edge cases handled:** The action renders no explicit body, so Rails returns 204 for API controllers. Cascading deletion of comments depends on the model.
**Suspected defect:** An unknown slug gives nil, so owner? raises NoMethodError (500).
**Confidence:** Medium — What happens to the comments and favorites of a deleted article?

### RULE-020: User deletion cascades
**Category:** Lifecycle
**Priority:** P0
**Source:** `app/models/user.rb:22-23`
**Anchor:** User
**Plain English:** Deleting a user deletes their articles and comments.
**Specification:**
  Given A user is destroyed
  When  destroy runs
  Then  Their articles and comments are destroyed too
**Parameters:** dependent: destroy
**Suspected defect:** Articles are destroyed without their own comments being cleaned up, because Article has no dependent option. Other users' comments on those articles may be orphaned. The followers join rows are not explicitly removed.
**Confidence:** Medium — Is cascade deletion of a user's content intended?

### RULE-021: Create article with tags
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/controllers/articles_controller.rb:25-35`
**Anchor:** ArticlesController.create
**Plain English:** An authenticated user creates an article they own, and its tags are synced after it is saved.
**Specification:**
  Given An authenticated user and an article payload with title, description, body and tagList
  When  They create an article
  Then  The article is built under the current user. If it saves, tags are synced and the article is returned. If not, the response is 422 with the errors.
**Parameters:** Permitted: title, description, body, tagList[]. Failure status: 422.
**Edge cases handled:** Tags are synced only after a successful save. The validation rules themselves are in the model, which is out of scope.
**Confidence:** High

### RULE-022: Favorite and unfavorite article
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/controllers/articles_controller.rb:57-67`
**Anchor:** ArticlesController.favorite/unfavorite
**Plain English:** An authenticated user can mark an article as a favorite or remove that mark, and the updated article is returned.
**Specification:**
  Given An authenticated user and an article
  When  They favorite or unfavorite it
  Then  The model records or removes the favorite, and the article is rendered from the current user's viewpoint.
**Edge cases handled:** Repeat favorites are handled in the model, which is out of scope.
**Suspected defect:** An unknown slug gives nil, so NoMethodError (500).
**Confidence:** Medium — Is favoriting idempotent, with a unique constraint in the model?

### RULE-023: Comment deletion limited to own comments
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/controllers/comments_controller.rb:18-20`
**Anchor:** CommentsController.destroy
**Plain English:** A user can delete only their own comments, by comment id.
**Specification:**
  Given A comment id
  When  A user deletes it
  Then  The comment is destroyed through the current user's comments association.
**Edge cases handled:** The comment is looked up through the user's own comments, so another user's comment is not found. The error path is not handled explicitly.
**Suspected defect:** The comment is not checked against the article from the URL, so any of the user's comments can be deleted through any article slug. A comment id belonging to someone else probably raises RecordNotFound, giving 404 rather than 401/403.
**Confidence:** Medium — Must the comment belong to the article in the URL? What response is expected for another user's comment?

### RULE-024: Comment creation attributed to current user
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/controllers/comments_controller.rb:8-16`
**Anchor:** CommentsController.create
**Plain English:** An authenticated user can add a comment to an article, and the comment belongs to them.
**Specification:**
  Given An existing article slug and a comment body
  When  A comment is posted
  Then  The comment is created with the current user as author and 201 is returned. If validation fails, the response is 422 with the errors.
**Parameters:** Only 'body' is permitted. Statuses: 201, 422.
**Edge cases handled:** An unknown article slug raises RecordNotFound, which Rails turns into 404.
**Confidence:** High

### RULE-025: Profile view, follow and unfollow
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/controllers/profiles_controller.rb:5-19`
**Anchor:** ProfilesController.show/follow/unfollow
**Plain English:** Anyone can view a profile. Authenticated users can follow or unfollow another user, and the response shows whether they follow that user.
**Specification:**
  Given A username
  When  A profile is viewed, followed or unfollowed
  Then  Show always reports following:false. Follow and unfollow change the relationship and return the current following status.
**Parameters:** Fields returned: username, bio, image, following.
**Edge cases handled:** 
**Suspected defect:** Show reports following as false even for an authenticated follower. An unknown username gives a nil user, so there is a NoMethodError (500) rather than 404. Nothing blocks following yourself.
**Confidence:** Medium — Should show report the real following status for a logged-in viewer? Should self-follow and unknown usernames be rejected?

### RULE-026: Current user view and self-update
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/controllers/users_controller.rb:4-24`
**Anchor:** UsersController.current/custom_update
**Plain English:** An authenticated user can read and update only their own account.
**Specification:**
  Given An authenticated user
  When  They view or update their account
  Then  The user is returned. An update that passes validation is saved. A failed update returns 422 with the errors.
**Parameters:** Updatable: username, email, password, image, bio.
**Edge cases handled:** The update targets @current_user only, so no other user can be edited.
**Confidence:** High

### RULE-027: User registration
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/controllers/users_controller.rb:8-16`
**Anchor:** UsersController.create
**Plain English:** Anyone can register an account with username, email, password, image and bio.
**Specification:**
  Given User details
  When  Registration is posted
  Then  The user is saved and returned with 201. If validation fails, the response is 422 {errors}.
**Parameters:** Permitted: username, email, password, image, bio. Statuses: 201, 422.
**Edge cases handled:** Validation rules such as uniqueness and password strength live in the model, which is out of scope.
**Confidence:** High

### RULE-028: Tag sync by find-or-create
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/article.rb:16-22`
**Anchor:** Article#sync_tags
**Plain English:** Tag names are looked up or created, then attached to the article.
**Specification:**
  Given A list of tag names
  When  sync_tags is called
  Then  Each tag is found or created by name and appended to the article's tags
**Edge cases handled:** New tags are created on demand.
**Suspected defect:** It only appends and never removes tags that are no longer in the list. Repeated calls or duplicate names can attach the same tag more than once, because there is no include? guard. Tag has no uniqueness validation.
**Confidence:** Medium — Should updating an article replace its tag list, and should tag names be unique?

### RULE-029: Favorite article idempotent
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/article.rb:24-26`
**Anchor:** Article#favorite
**Plain English:** A user can favorite an article once.
**Specification:**
  Given A user and an article
  When  the user favorites it
  Then  The user is added to the article's users unless already there
**Edge cases handled:** Favoriting twice does nothing.
**Confidence:** High

### RULE-030: Unfavorite article
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/article.rb:28-30`
**Anchor:** Article#unfavorite
**Plain English:** A user can remove their favorite.
**Specification:**
  Given A user
  When  the user unfavorites
  Then  The user is removed from the article's users
**Edge cases handled:** Deleting a non-member does nothing.
**Confidence:** High

### RULE-031: Comment belongs to user and article
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/comment.rb:4-5`
**Anchor:** Comment
**Plain English:** A comment needs an author and an article.
**Specification:**
  Given A comment
  When  it is saved without a user or article
  Then  Validation fails (belongs_to required by default, assuming the Rails default config)
**Confidence:** Medium — Is belongs_to_required_by_default enabled in this app's config?

### RULE-032: Follow user idempotent
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/user.rb:29-31`
**Anchor:** User#follow
**Plain English:** A user can follow another user once.
**Specification:**
  Given Two users
  When  A follows B
  Then  B is added to A's following unless already there
**Parameters:** join_table: followers
**Edge cases handled:** Following twice does nothing.
**Suspected defect:** There is no guard against following yourself.
**Confidence:** High

### RULE-033: Unfollow user
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/user.rb:33-35`
**Anchor:** User#unfollow
**Plain English:** A user can stop following another user.
**Specification:**
  Given A follows B
  When  A unfollows B
  Then  The relationship is removed
**Confidence:** High

### RULE-034: Article favorite and unfavorite
**Category:** Lifecycle
**Priority:** P1
**Source:** `config/routes.rb:11-12`
**Anchor:** scope :api
**Plain English:** A user favorites an article by POST and removes the favorite by DELETE on the same slug-based path.
**Specification:**
  Given An article slug
  When  POST or DELETE /api/articles/:slug/favorite
  Then  articles#favorite creates the favorite and articles#unfavorite retires it
**Edge cases handled:** These routes are declared before the articles resource.
**Confidence:** Medium — Does the controller require authentication for favorite and unfavorite?

### RULE-035: Profile view and follow/unfollow
**Category:** Lifecycle
**Priority:** P1
**Source:** `config/routes.rb:19-23`
**Anchor:** scope :profiles
**Plain English:** Profiles are viewed by username. A user follows with POST and unfollows with DELETE.
**Specification:**
  Given A username
  When  GET /api/profiles/:username, or POST or DELETE /api/profiles/:username/follow
  Then  profiles#show, follow or unfollow runs
**Edge cases handled:** 
**Confidence:** High

### RULE-036: Follow relationship record
**Category:** Lifecycle
**Priority:** P1
**Source:** `db/migrate/20230103085447_create_join_table_followers.rb:3-11`
**Also cited:** db/schema.rb:48-53
**Anchor:** CreateJoinTableFollowers.change
**Plain English:** A follow is a row that links a follower user to the user being followed.
**Specification:**
  Given User A follows user B
  When  The follow is recorded
  Then  A followers row is stored with follower_id and following_id
**Parameters:** Both ids are nullable integers with non-unique indexes. There is no foreign key. The table has no timestamps.
**Edge cases handled:** None handled. The schema does not prevent duplicate follows, self-follows, orphaned ids or NULL ids.
**Suspected defect:** The schema has no uniqueness constraint, foreign keys or NOT NULL on either id. A user could follow the same person several times, follow themselves, or leave dangling rows.; also There are no NOT NULL, uniqueness or foreign key constraints, so duplicate follows, self-follows and orphan follow rows are possible.
**Confidence:** Medium — Is duplicate-follow and self-follow prevention enforced in application code? Should deleting a user remove their follow rows? Also: Should duplicate follows and self-follows be blocked? If so, is that enforced in the application code?

### RULE-037: Article-tag association
**Category:** Lifecycle
**Priority:** P1
**Source:** `db/migrate/20230105020019_create_join_table_articles_tags.rb:3-5`
**Also cited:** db/schema.rb:26-30
**Anchor:** CreateJoinTableArticlesTags.change
**Plain English:** Articles can carry many tags, and a tag can apply to many articles.
**Specification:**
  Given An article is tagged
  When  The tag link is saved
  Then  A row is added to the articles_tags join table
**Parameters:** The join table has article_id and tag_id, both NOT NULL by default, and no primary key. The index is declared as %i[:article_id, :tag_id].
**Edge cases handled:** None.
**Suspected defect:** The index is written as %i[:article_id, :tag_id]. That creates one symbol-array element per token, with colons and commas inside the names. It is likely an invalid or wrong column list and not the intended composite index. The index is also not unique, so duplicate article-tag pairs are allowed. There are no foreign keys.; also The index on articles_tags is built on literal string expressions, not on the columns, and it is not unique. Tag lookups are therefore not indexed, and the same tag can be attached to an article more than once.
**Confidence:** Medium — Does this migration run as intended? Is the schema.rb index on articles_tags correct? Should duplicate article-tag pairs be blocked? Also: Should an article be allowed to have the same tag twice? Was the articles_tags index meant to be a unique composite index on (article_id, tag_id)?

### RULE-038: Article favorites (article-user association)
**Category:** Lifecycle
**Priority:** P1
**Source:** `db/migrate/20230105054435_create_join_table_articles_users.rb:3-5`
**Also cited:** db/schema.rb:32-36
**Anchor:** CreateJoinTableArticlesUsers.change
**Plain English:** A join table links users to articles. It most likely records favorites, but the migration does not say so.
**Specification:**
  Given A user is linked to an article
  When  The link is saved
  Then  A row is added to articles_users with article_id and user_id
**Parameters:** Both columns are NOT NULL by default. The composite index is non-unique. There are no foreign keys and no timestamps.
**Edge cases handled:** None. Duplicate pairs are allowed.
**Suspected defect:** The same user can be linked to an article more than once, which would inflate favorite counts.; also A user can favorite the same article several times, because the index is not unique and there are no foreign keys.
**Confidence:** Low — Does articles_users represent favorites? Is a duplicate pair prevented in application code? Also: Is this join table the favorites feature? Should a favorite be unique per user and article?

### RULE-039: Cascading deletion is not defined for users and articles
**Category:** Lifecycle
**Priority:** P1
**Source:** `db/schema.rb:74-76`
**Anchor:** module level
**Plain English:** The schema has no automatic cleanup when a user or article is retired, and no soft-delete or status column exists.
**Specification:**
  Given A user or article is retired
  When  Deletion is attempted
  Then  Deletion is blocked by the foreign keys if dependent articles or comments exist. The join rows in articles_tags, articles_users and followers have no constraints, so they are left behind.
**Parameters:** The schema has no status or deleted_at fields.
**Edge cases handled:** Application-level dependent: :destroy may handle this, but it is outside this module.
**Confidence:** Medium — Does the application delete dependent records in code? How are accounts and articles retired?

### RULE-040: Record creation and update timestamps
**Category:** Lifecycle
**Priority:** P2
**Source:** `db/schema.rb:20-21`
**Anchor:** create_table articles
**Plain English:** Articles, comments, tags and users all record when they were created and last updated.
**Specification:**
  Given A record is created or updated
  When  It is saved
  Then  created_at and updated_at must be set
**Parameters:** null: false on both columns, in every table except the join tables and followers
**Edge cases handled:** Join tables and followers have no timestamps, so there is no record of when a favorite, tag link or follow happened.
**Confidence:** High

### RULE-041: Seed demo users
**Category:** Lifecycle
**Priority:** P2
**Source:** `db/seeds.rb:1-5`
**Plain English:** Seeding creates three demo users (John, Steve, Jenna), each with a known shared password.
**Specification:**
  Given The seed task is run
  When  db:seed executes
  Then  Three users are created. Their passwords are set through the password attribute.
**Parameters:** Usernames John, Steve and Jenna. Emails are john@email.com, steve@email.com and jenna@email.com. All three share the password "se****".
**Edge cases handled:** User.create with an array does not raise on validation failure. If the data is already seeded, the uniqueness validations or indexes fail silently and no duplicates are created. The seed is not idemp…
**Suspected defect:** The seed creates users with a shared, easily guessed password. It is harmless in development but a risk if it is run in production.
**Confidence:** High

## Policy

### RULE-042: Bearer token required for protected endpoints
**Category:** Policy
**Priority:** P0
**Source:** `app/controllers/application_controller.rb:4-18`
**Anchor:** ApplicationController#authorize_request
**Plain English:** Every request must carry a valid signed token that maps to an existing user, unless the endpoint is explicitly exempted.
**Specification:**
  Given A request to any endpoint not exempted from authorization
  When  The Authorization header is decoded and the user_id in it is looked up
  Then  The user becomes the current user. If the token fails to decode or the user does not exist, the response is 401 {errors:'Unauthorized'}.
  And   The last space-separated token of the header is used, so the 'Token xxx' and 'Bearer xxx' prefixes both work.
**Parameters:** Header: Authorization. Error body: {errors:'Unauthorized'}. Status: 401.
**Edge cases handled:** Missing header: nil is passed to decode, and the outcome depends on JsonWebToken.decode, which is outside this module. Deleted user: RecordNotFound gives 401. Malformed or expired token: JWT::DecodeE…
**Suspected defect:** Only RecordNotFound and JWT::DecodeError are rescued. If decode on a nil header raises another error, such as NoMethodError, it would return 500 instead of 401. This is unverified because JsonWebToken is out of scope.
**Confidence:** Medium — What does JsonWebToken.decode do with a nil header, and how does it handle token expiry?

### RULE-043: Password stored as a digest
**Category:** Policy
**Priority:** P0
**Source:** `db/migrate/20221220075745_create_users.rb:6-6`
**Also cited:** db/schema.rb:65-65
**Anchor:** CreateUsers.change
**Plain English:** Passwords are kept only as a digest and never as plain text.
**Specification:**
  Given A user is registered
  When  The record is persisted
  Then  Only a password_digest string is stored
**Parameters:** password_digest is a string column. The column is nullable. The hashing algorithm is not defined here.
**Edge cases handled:** None.
**Confidence:** Medium — Is a password required at the model level? The schema allows a NULL digest. Also: Is has_secure_password used, and does it enforce password presence and a minimum length?

### RULE-044: Feed of followed users' articles
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/articles_controller.rb:15-19`
**Anchor:** ArticlesController.feed
**Plain English:** The feed shows articles written by users related to the current user through the 'followers' association, newest first.
**Specification:**
  Given An authenticated user
  When  They request the feed
  Then  Articles whose author is in @current_user.followers are returned in created_at descending order.
**Edge cases handled:** Offset and limit are not applied to the feed.
**Suspected defect:** A feed should contain articles from the people the user follows. This code uses the 'followers' association, which may be the wrong direction. The direction depends on the model, which is out of scope.
**Confidence:** Low — Does User#followers return the users I follow or the users who follow me? The feed should show articles from the people I follow.

### RULE-045: Public article listing with filters and pagination
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/articles_controller.rb:4-13`
**Anchor:** ArticlesController#index
**Plain English:** Articles are listed newest first. They can be filtered by tag, author or favoriting user, and paged by offset and limit.
**Specification:**
  Given A request to list articles
  When  Filter or paging params are present
  Then  Articles are ordered by created_at descending. Offset and limit are applied only when BOTH are present. Tag, author and favorited filters are applied when present. The response is {articles, articlesCount}.
**Parameters:** Sort: created_at desc. No default limit.
**Edge cases handled:** If only offset or only limit is given, paging is ignored and all articles are returned. articlesCount is computed on the relation after offset and limit.
**Suspected defect:** Line 8 calls 'fitler_by_tag', which looks like a typo. Unless the model defines that same misspelling, filtering by tag raises NoMethodError. Also, articlesCount is the count of the paged relation, not the total, and the endpoint requires authentication because the before_action is not skipped.
**Confidence:** Medium — Does Article define 'fitler_by_tag' (misspelled) or 'filter_by_tag'? Should article listing be public, and should articlesCount be the total before paging?

### RULE-046: Comment listing returns all comments
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/comments_controller.rb:4-6`
**Anchor:** CommentsController.index
**Plain English:** The comments endpoint returns every comment in the system, not just those of the requested article.
**Specification:**
  Given An article slug
  When  Comments are listed
  Then  Comment.all is returned.
**Edge cases handled:** 
**Suspected defect:** Comments are not scoped to @article, so comments leak across articles.
**Confidence:** High

### RULE-047: Token signing with the application secret
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/concerns/json_web_token.rb:6-10`
**Anchor:** JsonWebToken.encode
**Plain English:** Tokens are signed with the application's secret key base, so only this application can issue tokens it will accept.
**Specification:**
  Given A payload
  When  A token is encoded
  Then  The token is signed with the secret key base, using the JWT library's default algorithm (the code names none)
**Parameters:** SECRET_KEY = Rails.application.secrets.secret_key_base.to_s (value not shown; masked preview ****); Algorithm: not set in code, so the library default applies (HS256 in the jwt gem)
**Edge cases handled:** A nil secret becomes an empty string through to_s. Tokens would then be signed with an empty key and nothing would raise an error.
**Suspected defect:** The secret is read once when the module loads. If secret_key_base is missing, the key silently becomes an empty string. Rails.application.secrets is also deprecated in newer Rails versions.
**Confidence:** Medium — P0 demoted by the panel: The cited lines support the rule. SECRET_KEY is set once at module load from Rails.application.secrets.secret_key_base.to_s (line 6). A nil value becomes an empty string through to_s, with no error raised. encode sets payload[:exp] to exp.to_i (default 48 hours from now) and calls JWT.encode(payload, SECRET_KEY) with no algorithm argument (lines 8-10). The library default…

### RULE-048: Token lifetime of 48 hours
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/concerns/json_web_token.rb:8-9`
**Anchor:** JsonWebToken.encode
**Plain English:** An authentication token expires 48 hours after it is issued, unless the caller supplies a different expiry.
**Specification:**
  Given A payload is to be turned into a token
  When  No explicit expiry is passed to encode
  Then  The expiry is set to 48 hours from now, stored as integer epoch seconds in the payload's exp claim
  And   If the caller passes an expiry, that value replaces the default. The payload's exp is overwritten either way.
**Parameters:** default expiry = 48.hours.from_now; exp = exp.to_i (whole seconds, fractional part truncated)
**Edge cases handled:** A caller-supplied expiry overrides the default; Any exp already in the payload is overwritten; The caller's payload hash is modified in place
**Confidence:** High

### RULE-049: Public endpoints exempt from authentication
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/tags_controller.rb:2-6`
**Anchor:** TagsController.index
**Plain English:** Anyone can list tag names without logging in.
**Specification:**
  Given Any request
  When  Tags are requested
  Then  All tag names are returned.
**Parameters:** Other exemptions: login (AuthenticationController, all actions), user registration (UsersController.create at users_controller.rb:2), profile show (ProfilesController:2).
**Edge cases handled:** 
**Confidence:** High

### RULE-050: User JSON exposes only public profile fields
**Category:** Policy
**Priority:** P1
**Source:** `app/models/user.rb:37-39`
**Anchor:** User#as_json
**Plain English:** A serialized user shows only email, username, bio and image, so the password digest is never exposed.
**Specification:**
  Given A user
  When  serialized
  Then  Only email, username, bio and image are included
**Parameters:** only: email, username, bio, image
**Confidence:** High

### RULE-051: Slug-keyed articles with nested comments and feed
**Category:** Policy
**Priority:** P1
**Source:** `config/routes.rb:14-17`
**Anchor:** scope :api
**Plain English:** Articles are addressed by slug. Comments are nested under an article, with index, create and destroy only. A collection-level feed exists.
**Specification:**
  Given An article slug
  When  Any request to /api/articles/:slug/comments or GET /api/articles/feed
  Then  comments#index, create or destroy runs, or articles#feed runs
**Parameters:** param: :slug; comments only: [:index, :create, :destroy]
**Edge cases handled:** Comments can't be updated or shown individually. The feed route is a collection route, so it doesn't collide with :slug.
**Confidence:** High

### RULE-052: Public unscoped CRUD exposure for comments, tags, articles
**Category:** Policy
**Priority:** P1
**Source:** `config/routes.rb:2-4`
**Plain English:** Full REST resources for comments, tags and articles are exposed at the root path, outside the /api scope.
**Specification:**
  Given A request to a root-level path such as /articles, /tags or /comments
  When  The router matches a standard REST verb and path
  Then  The request is dispatched to the matching controller action, with no route-level restriction on actions
  And   Authorization depends entirely on the controllers, which this file doesn't show
**Parameters:** resources :comments, :tags, :articles with no only/except
**Edge cases handled:** Articles are keyed by :id here. The /api version below is keyed by :slug.
**Suspected defect:** These routes duplicate the /api routes and expose destroy, update and create for tags and comments without the /api prefix. This is probably unintended.
**Confidence:** Medium — Are the root-level /comments, /tags and /articles routes intentionally public, or are they scaffold leftovers to remove?

### RULE-053: Login endpoint
**Category:** Policy
**Priority:** P1
**Source:** `config/routes.rb:6-6`
**Anchor:** scope :api
**Plain English:** Users authenticate by POSTing to /api/auth/login.
**Specification:**
  Given A client with credentials
  When  POST /api/auth/login
  Then  authentication#login handles it
**Edge cases handled:** 
**Confidence:** High

### RULE-054: User registration and profile lookup; only show and create
**Category:** Policy
**Priority:** P1
**Source:** `config/routes.rb:7-7`
**Anchor:** scope :api
**Plain English:** Under /api, users can only be created (registered) or viewed. There is no list, update or delete through the resource route.
**Specification:**
  Given A request to /api/users
  When  POST /api/users or GET /api/users/:id
  Then  users#create or users#show runs
**Parameters:** only: [:show, :create]
**Edge cases handled:** Other actions on this resource are not routed.
**Confidence:** High

### RULE-055: Current user read and update
**Category:** Policy
**Priority:** P1
**Source:** `config/routes.rb:8-9`
**Anchor:** scope :api
**Plain English:** The current user is fetched with GET /api/user and updated with PUT /api/user.
**Specification:**
  Given An authenticated client
  When  GET or PUT /api/user
  Then  users#current or users#custom_update runs
**Edge cases handled:** PATCH isn't routed for update. Only PUT is.
**Confidence:** High

### RULE-056: Article slug lookup index (not unique)
**Category:** Policy
**Priority:** P1
**Source:** `db/migrate/20230104113934_create_articles.rb:13-13`
**Anchor:** CreateArticles.change
**Plain English:** Articles are looked up by slug, but the schema does not make slugs unique.
**Specification:**
  Given Two articles have the same slug
  When  They are saved
  Then  The database accepts both, because the slug index is non-unique
**Parameters:** Non-unique index on articles.slug.
**Edge cases handled:** Title, slug, description and body are all nullable. No length limits apply except the database defaults.
**Suspected defect:** If slugs are used as the public article identifier, the lack of a unique constraint could cause ambiguous lookups.
**Confidence:** Medium — Is slug uniqueness guaranteed in application code? What should happen when two titles produce the same slug?

### RULE-057: Article lookup by slug
**Category:** Policy
**Priority:** P2
**Source:** `app/controllers/articles_controller.rb:71-73`
**Anchor:** ArticlesController.set_article!
**Plain English:** Articles are addressed by slug. The bang in the name suggests the lookup should fail loudly, but it does not.
**Specification:**
  Given A slug param
  When  A single-article action runs
  Then  The article is found by slug, or nil is returned.
**Edge cases handled:** 
**Suspected defect:** find_by_slug (without a bang) returns nil, and no 404 is rendered. Show would likely return an error or null body.
**Confidence:** Medium — What should a missing article return? Is 404 expected?

### RULE-058: Article filter scopes
**Category:** Policy
**Priority:** P2
**Source:** `app/models/article.rb:12-14`
**Anchor:** Article scopes
**Plain English:** Articles can be filtered by tag, author username, or the username of a user who favorited them.
**Specification:**
  Given A filter value
  When  the scope is applied
  Then  The query joins the related table and matches the name or username exactly
**Suspected defect:** The tag scope is misspelled as 'fitler_by_tag'. Callers must use the misspelled name.
**Confidence:** High

### RULE-059: Follow check
**Category:** Policy
**Priority:** P2
**Source:** `app/models/user.rb:25-27`
**Anchor:** User#does_follow_another_user
**Plain English:** Reports whether this user follows another user.
**Specification:**
  Given Two users
  When  checked
  Then  Returns following.include?(user)
**Confidence:** High

### RULE-060: Tag listing
**Category:** Policy
**Priority:** P2
**Source:** `config/routes.rb:25-25`
**Anchor:** scope :api
**Plain English:** Tags are listed read-only at /api/tags.
**Specification:**
  Given A client
  When  GET /api/tags
  Then  tags#index runs
**Parameters:** only: :index
**Edge cases handled:** 
**Confidence:** High

### RULE-061: Optional profile image and bio
**Category:** Policy
**Priority:** P2
**Source:** `db/migrate/20221220075745_create_users.rb:15-16`
**Anchor:** CreateUsers.change
**Plain English:** A user may register without a profile image or a bio.
**Specification:**
  Given A user is created
  When  No image or bio is supplied
  Then  The record is stored with NULL in those columns
**Parameters:** users.image and users.bio are nullable. The bio is a text column with no length limit.
**Edge cases handled:** These calls only restate the default, because columns are nullable by default.
**Confidence:** High

## Rules requiring SME confirmation

- **RULE-003** (Medium): Should 'following' mean the viewer follows the comment author?
- **RULE-004** (Medium): Should an unknown slug return 404? Should updating tagList re-sync tags? Panel questioned fidelity: The core flow matches the code. At lines 38-40 a non-owner gets render_unauthorized, which the rule says is 401 (I didn't open application_controller.rb to confirm the status). At lines 42-43 an owner's update is saved and the article is returned. At lines 44-45 a failed validation returns 422 with…
- **RULE-005** (Medium): How long is the token valid, and does User#as_json exclude the password digest?
- **RULE-006** (Medium): Which callers invoke decode, and how do they turn the exceptions into HTTP responses, for example a 401? Panel questioned fidelity: The rule is mostly right but overstates expiry enforcement. Line 14 calls JWT.decode(token, SECRET_KEY) with default verification. That checks the HMAC signature, and it takes the algorithm from the library defaults (the call passes none), so the signature check is r…
- **RULE-007** (Medium): Should there be email format and minimum password length rules? How are profile updates done without a password?
- **RULE-008** (Medium): Should usernames be compared case-insensitively? Should a blank or NULL username be rejected? Model-level validations may cover this, but they are outside this module.
- **RULE-009** (Medium): Is email case-insensitive for uniqueness? Is it normalised to lowercase before it is saved?
- **RULE-010** (Medium): Panel questioned fidelity: The main claim is correct. Line 8, 't.belongs_to :user, null: false, foreign_key: true', creates 'articles.user_id' as NOT NULL with a foreign key to 'users'. A NULL or nonexistent user_id is rejected at the database level. The edge case is wrong, though. The foreign key has no 'on_delete' cascade, but 'app/models/user.rb:22' declares 'has_many :articles, dependent: :de…
- **RULE-014** (Medium): Should titles and slugs be unique on update too, and should the check be case-insensitive?
- **RULE-017** (Medium): Should tag names be normalised for case?
- **RULE-018** (Medium): P0 demoted by the panel: I re-derived this from the cited lines, and the rule matches them. Lines 5-6 declare 'article' and 'user' with 'belongs_to ... null: false, foreign_key: true'. That creates 'article_id' and 'user_id' columns that are NOT NULL and have foreign keys. The database will therefore reject an insert where either is NULL or points to a missing row. Line 4 is a plain 't.text :body…
- **RULE-019** (Medium): What happens to the comments and favorites of a deleted article?
- **RULE-020** (Medium): Is cascade deletion of a user's content intended?
- **RULE-022** (Medium): Is favoriting idempotent, with a unique constraint in the model?
- **RULE-023** (Medium): Must the comment belong to the article in the URL? What response is expected for another user's comment?
- **RULE-025** (Medium): Should show report the real following status for a logged-in viewer? Should self-follow and unknown usernames be rejected?
- **RULE-028** (Medium): Should updating an article replace its tag list, and should tag names be unique?
- **RULE-031** (Medium): Is belongs_to_required_by_default enabled in this app's config?
- **RULE-034** (Medium): Does the controller require authentication for favorite and unfavorite?
- **RULE-036** (Medium): Is duplicate-follow and self-follow prevention enforced in application code? Should deleting a user remove their follow rows? Also: Should duplicate follows and self-follows be blocked? If so, is that enforced in the application code?
- **RULE-037** (Medium): Does this migration run as intended? Is the schema.rb index on articles_tags correct? Should duplicate article-tag pairs be blocked? Also: Should an article be allowed to have the same tag twice? Was the articles_tags index meant to be a unique composite index on (article_id, tag_id)?
- **RULE-038** (Low): Does articles_users represent favorites? Is a duplicate pair prevented in application code? Also: Is this join table the favorites feature? Should a favorite be unique per user and article?
- **RULE-039** (Medium): Does the application delete dependent records in code? How are accounts and articles retired?
- **RULE-042** (Medium): What does JsonWebToken.decode do with a nil header, and how does it handle token expiry?
- **RULE-043** (Medium): Is a password required at the model level? The schema allows a NULL digest. Also: Is has_secure_password used, and does it enforce password presence and a minimum length?
- **RULE-044** (Low): Does User#followers return the users I follow or the users who follow me? The feed should show articles from the people I follow.
- **RULE-045** (Medium): Does Article define 'fitler_by_tag' (misspelled) or 'filter_by_tag'? Should article listing be public, and should articlesCount be the total before paging?
- **RULE-047** (Medium): P0 demoted by the panel: The cited lines support the rule. SECRET_KEY is set once at module load from Rails.application.secrets.secret_key_base.to_s (line 6). A nil value becomes an empty string through to_s, with no error raised. encode sets payload[:exp] to exp.to_i (default 48 hours from now) and calls JWT.encode(payload, SECRET_KEY) with no algorithm argument (lines 8-10). The library default…
- **RULE-052** (Medium): Are the root-level /comments, /tags and /articles routes intentionally public, or are they scaffold leftovers to remove?
- **RULE-056** (Medium): Is slug uniqueness guaranteed in application code? What should happen when two titles produce the same slug?
- **RULE-057** (Medium): What should a missing article return? Is 404 expected?

## Rules folded into another

These rules described the same behavior as another rule in a different place, so they were merged into it (the kept rule lists their locations under the citation):

- User email must be unique (db/schema.rb:70-70) into Unique email
- Username must be unique (db/schema.rb:71-71) into Unique username
- Article must have an author (db/schema.rb:19-19) into Article belongs to a required author
- Comment must reference an article and an author (db/schema.rb:40-41) into Comment requires an article and an author
- Tag names are unique (db/schema.rb:59-59) into Unique tag name
- User credentials stored as a password digest (db/schema.rb:65-65) into Password stored as a digest
- Article–tag association (db/schema.rb:26-30) into Article-tag association
- Article favorites (db/schema.rb:32-36) into Article favorites (article-user association)
- User follow relationships (db/schema.rb:48-53) into Follow relationship record
