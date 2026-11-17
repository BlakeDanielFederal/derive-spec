# Business Rules — ruby-on-rails-realworld-example-app

At extraction: 85 confirmed rules (13 P0); later stages may add or correct rules below. Each citation was checked by a second agent that read the cited lines; 2 candidate rules were refuted and left out.

| ID | Name | Category | Priority | Source | Confidence |
|---|---|---|---|---|---|
| RULE-001 | Slug derived from title on every save | Calculation | P1 | `app/models/article.rb:43-45` | Medium |
| RULE-002 | Article representation with favorites and tags | Calculation | P2 | `app/models/article.rb:32-39` | Medium |
| RULE-003 | Comment representation with author following flag | Calculation | P2 | `app/models/comment.rb:7-12` | Medium |
| RULE-004 | Test static file serving with 1-hour cache header | Calculation | P2 | `config/environments/test.rb:20-23` | High |
| RULE-005 | Only the author may edit an article | Validation | P0 | `app/controllers/articles_controller.rb:37-47` | Medium |
| RULE-006 | Login with email and password | Validation | P0 | `app/controllers/authentication_controller.rb:4-13` | High |
| RULE-007 | Token signature and expiry verification | Validation | P0 | `app/controllers/concerns/json_web_token.rb:13-16` | Medium |
| RULE-008 | User registration | Validation | P0 | `app/controllers/users_controller.rb:8-16` | High |
| RULE-009 | User requires username, email and password | Validation | P0 | `app/models/user.rb:6-7` | Medium |
| RULE-010 | Email and username unique on registration | Validation | P0 | `app/models/user.rb:8-8` | Medium |
| RULE-011 | Unique email | Validation | P0 | `db/migrate/20221220075745_create_users.rb:14-14` | High |
| RULE-012 | Article must belong to an author | Validation | P0 | `db/migrate/20230104113934_create_articles.rb:8-8` | Medium |
| RULE-013 | Article lookup by slug without not-found handling | Validation | P1 | `app/controllers/articles_controller.rb:71-73` | High |
| RULE-014 | Article requires title, description and body | Validation | P1 | `app/models/article.rb:4-4` | High |
| RULE-015 | Article title unique on creation | Validation | P1 | `app/models/article.rb:5-5` | Medium |
| RULE-016 | Comment body required on creation | Validation | P1 | `app/models/comment.rb:2-2` | High |
| RULE-017 | Comment belongs to a user and an article | Validation | P1 | `app/models/comment.rb:4-5` | Medium |
| RULE-018 | Development fails loudly on pending migrations | Validation | P1 | `config/environments/development.rb:51-51` | High |
| RULE-019 | Unique username | Validation | P1 | `db/migrate/20221220075745_create_users.rb:13-13` | High |
| RULE-020 | Unique tag name | Validation | P1 | `db/migrate/20230105013511_create_tags.rb:9-9` | High |
| RULE-021 | Comment must belong to an article and an author | Validation | P1 | `db/migrate/20230106035813_create_comments.rb:5-6` | Medium |
| RULE-022 | Article, tag and favourite join rows require both ids | Validation | P1 | `db/schema.rb:26-36` | Medium |
| RULE-023 | Only the author may delete an article | Lifecycle | P0 | `app/controllers/articles_controller.rb:49-55` | High |
| RULE-024 | Users delete only their own comments | Lifecycle | P0 | `app/controllers/comments_controller.rb:18-20` | Medium |
| RULE-025 | Article creation with tag sync | Lifecycle | P1 | `app/controllers/articles_controller.rb:25-35` | High |
| RULE-026 | Favorite / unfavorite article | Lifecycle | P1 | `app/controllers/articles_controller.rb:57-67` | Medium |
| RULE-027 | Comment creation attributed to current user | Lifecycle | P1 | `app/controllers/comments_controller.rb:8-16` | High |
| RULE-028 | Profile follow/unfollow | Lifecycle | P1 | `app/controllers/profiles_controller.rb:9-19` | Medium |
| RULE-029 | Update own account | Lifecycle | P1 | `app/controllers/users_controller.rb:18-24` | High |
| RULE-030 | Tag sync by name with find-or-create | Lifecycle | P1 | `app/models/article.rb:16-22` | Medium |
| RULE-031 | Favorite an article (idempotent) | Lifecycle | P1 | `app/models/article.rb:24-26` | High |
| RULE-032 | Unfavorite an article | Lifecycle | P1 | `app/models/article.rb:28-30` | High |
| RULE-033 | Deleting a user deletes their articles and comments | Lifecycle | P1 | `app/models/user.rb:22-23` | Medium |
| RULE-034 | Follow and unfollow users | Lifecycle | P1 | `app/models/user.rb:25-35` | Medium |
| RULE-035 | Production loads code once, up front, with no reloading | Lifecycle | P1 | `config/environments/production.rb:7-13` | High |
| RULE-036 | Article favorite/unfavorite toggling | Lifecycle | P1 | `config/routes.rb:11-12` | Medium |
| RULE-037 | Follow/unfollow profile lifecycle | Lifecycle | P1 | `config/routes.rb:19-23` | Medium |
| RULE-038 | Follow relationship record | Lifecycle | P1 | `db/migrate/20230103085447_create_join_table_followers.rb:3-11` | Medium |
| RULE-039 | Article-tag association | Lifecycle | P1 | `db/migrate/20230105020019_create_join_table_articles_tags.rb:3-5` | Medium |
| RULE-040 | Article favorites association | Lifecycle | P1 | `db/migrate/20230105054435_create_join_table_articles_users.rb:3-5` | Low |
| RULE-041 | Development reloads code and does not eager load | Lifecycle | P2 | `config/environments/development.rb:9-12` | High |
| RULE-042 | Created/updated timestamps | Lifecycle | P2 | `db/migrate/20221220075745_create_users.rb:10-10` | High |
| RULE-043 | Schema defines no state or status fields | Lifecycle | P2 | `db/schema.rb:13-77` | High |
| RULE-044 | Record timestamps | Lifecycle | P2 | `db/schema.rb:20-69` | Medium |
| RULE-045 | Seed demo users | Lifecycle | P2 | `db/seeds.rb:1-5` | High |
| RULE-046 | Bearer token required for API access | Policy | P0 | `app/controllers/application_controller.rb:4-18` | High |
| RULE-047 | Signing secret source | Policy | P0 | `app/controllers/concerns/json_web_token.rb:6-6` | Medium |
| RULE-048 | Password stored as digest | Policy | P0 | `db/migrate/20221220075745_create_users.rb:6-6` | Medium |
| RULE-049 | Owner check helper | Policy | P1 | `app/controllers/application_controller.rb:20-22` | High |
| RULE-050 | Feed of followed users' articles | Policy | P1 | `app/controllers/articles_controller.rb:15-19` | Low |
| RULE-051 | Article listing newest first with optional filters | Policy | P1 | `app/controllers/articles_controller.rb:4-13` | Medium |
| RULE-052 | Comment list returns all comments | Policy | P1 | `app/controllers/comments_controller.rb:4-6` | High |
| RULE-053 | Token expiry window | Policy | P1 | `app/controllers/concerns/json_web_token.rb:8-11` | Medium |
| RULE-054 | Public endpoints exempt from authentication | Policy | P1 | `app/controllers/tags_controller.rb:2-2` | Medium |
| RULE-055 | Article filters by tag, author, favoriter | Policy | P1 | `app/models/article.rb:12-14` | Medium |
| RULE-056 | User public representation limited to safe fields | Policy | P1 | `app/models/user.rb:37-39` | High |
| RULE-057 | API-only request pipeline | Policy | P1 | `config/application.rb:25-25` | High |
| RULE-058 | Production hides detailed error reports | Policy | P1 | `config/environments/production.rb:16-16` | High |
| RULE-059 | Production static file serving is opt-in via environment variable | Policy | P1 | `config/environments/production.rb:24-24` | High |
| RULE-060 | Uploaded files stored on local disk in every environment | Policy | P1 | `config/environments/production.rb:34-34` | Medium |
| RULE-061 | Production schema is not dumped after migrations | Policy | P1 | `config/environments/production.rb:85-85` | High |
| RULE-062 | Test environment raises exceptions and disables CSRF and caching | Policy | P1 | `config/environments/test.rb:26-34` | High |
| RULE-063 | Test emails are captured and not delivered | Policy | P1 | `config/environments/test.rb:44-44` | High |
| RULE-064 | Sensitive request parameters are masked in logs | Policy | P1 | `config/initializers/filter_parameter_logging.rb:6-8` | High |
| RULE-065 | Unprefixed duplicate resources (comments, tags, articles) | Policy | P1 | `config/routes.rb:2-4` | Medium |
| RULE-066 | Public API route surface for auth, users and profiles | Policy | P1 | `config/routes.rb:5-23` | Medium |
| RULE-067 | Article slug lookup (non-unique) | Policy | P1 | `db/migrate/20230104113934_create_articles.rb:13-13` | Medium |
| RULE-068 | Public profile always shows not following | Policy | P2 | `app/controllers/profiles_controller.rb:5-7` | High |
| RULE-069 | Tag listing | Policy | P2 | `app/controllers/tags_controller.rb:4-6` | High |
| RULE-070 | Default sender address for outgoing email | Policy | P2 | `app/mailers/application_mailer.rb:2-2` | Medium |
| RULE-071 | Shared mailer layout | Policy | P2 | `app/mailers/application_mailer.rb:3-3` | High |
| RULE-072 | Rails 7.0 framework defaults | Policy | P2 | `config/application.rb:12-12` | High |
| RULE-073 | Development shows full errors and server timing | Policy | P2 | `config/environments/development.rb:15-18` | High |
| RULE-074 | Development caching is toggled by a marker file | Policy | P2 | `config/environments/development.rb:22-31` | High |
| RULE-075 | Development mailer errors ignored; deprecations logged but disallowed list empty | Policy | P2 | `config/environments/development.rb:37-48` | High |
| RULE-076 | Production log level and request tagging | Policy | P2 | `config/environments/production.rb:46-49` | High |
| RULE-077 | Production locale fallback and mailer caching | Policy | P2 | `config/environments/production.rb:58-66` | High |
| RULE-078 | Production suppresses deprecation reports and uses full log formatter | Policy | P2 | `config/environments/production.rb:69-72` | High |
| RULE-079 | Production logs to stdout when requested | Policy | P2 | `config/environments/production.rb:78-82` | High |
| RULE-080 | Test eager loading only in CI | Policy | P2 | `config/environments/test.rb:17-17` | High |
| RULE-081 | Test deprecations go to stderr | Policy | P2 | `config/environments/test.rb:47-53` | High |
| RULE-082 | Development worker timeout | Policy | P2 | `config/puma.rb:14-14` | High |
| RULE-083 | Listening port, environment and pidfile defaults | Policy | P2 | `config/puma.rb:18-25` | High |
| RULE-084 | Server concurrency limits | Policy | P2 | `config/puma.rb:7-9` | High |
| RULE-085 | Optional profile image and bio | Policy | P2 | `db/migrate/20221220075745_create_users.rb:15-16` | High |

## Calculation

### RULE-001: Slug derived from title on every save
**Category:** Calculation
**Priority:** P1
**Source:** `app/models/article.rb:43-45`
**Anchor:** Article#generate_slug
**Plain English:** The article's URL slug is generated from its title each time it is saved.
**Specification:**
  Given An article being saved (before_save callback)
  When  The save happens, on create or update
  Then  slug is set to title.parameterize (lowercased, URL-safe, hyphen-separated)
**Parameters:** transform: String#parameterize
**Edge cases handled:** Renaming an article changes its slug, so old URLs stop resolving; A title made only of symbols could parameterize to an empty slug
**Suspected defect:** The slug is recomputed on every save. Links to the old slug break after a title edit. Nothing guarantees the slug is unique or non-empty.
**Confidence:** Medium — P0 demoted by the panel: Slug generation is presentation and URL behavior. It can break links but has no compliance or financial impact.. Confirm the priority with an SME.

### RULE-002: Article representation with favorites and tags
**Category:** Calculation
**Priority:** P2
**Source:** `app/models/article.rb:32-39`
**Anchor:** Article#as_json
**Plain English:** An article is presented with its author, whether the viewer favorited it, its favorite count and its tag names.
**Specification:**
  Given An article and an optional viewing user
  When  The article is serialized
  Then  id and user_id are omitted. author = the article's user. favorited = users.include?(current_user). favoritesCount = users.count. tagList = tag names.
**Parameters:** excluded fields: id, user_id
**Edge cases handled:** With no current_user (nil), favorited is false
**Suspected defect:** The author object comes from User#as_json, which exposes the email. The 'following' flag for the author is not included.
**Confidence:** Medium — Is it intended that an article's author email is returned to every reader?

### RULE-003: Comment representation with author following flag
**Category:** Calculation
**Priority:** P2
**Source:** `app/models/comment.rb:7-12`
**Anchor:** Comment#as_json
**Plain English:** A comment is presented with its author and whether the viewing user follows that author.
**Specification:**
  Given A comment and an optional viewer
  When  The comment is serialized
  Then  id and user_id are omitted. author = user. following = whether the comment author's following list includes current_user.
**Parameters:** excluded fields: id, user_id
**Edge cases handled:** With no current_user, following is false
**Suspected defect:** following is computed as user.following.include?(current_user), which checks whether the comment author follows the viewer. The intended meaning is probably whether the viewer follows the author, so the direction looks reversed.
**Confidence:** Medium — Should 'following' mean the viewer follows the comment author? The code checks the opposite direction.

### RULE-004: Test static file serving with 1-hour cache header
**Category:** Calculation
**Priority:** P2
**Source:** `config/environments/test.rb:20-23`
**Plain English:** In tests, public files are served with a 1-hour cache lifetime.
**Specification:**
  Given Test environment
  When  A static file is requested
  Then  Cache-Control is public, max-age=3600
**Parameters:** 1.hour.to_i = 3600 s
**Edge cases handled:** None.
**Confidence:** High

## Validation

### RULE-005: Only the author may edit an article
**Category:** Validation
**Priority:** P0
**Source:** `app/controllers/articles_controller.rb:37-47`
**Anchor:** ArticlesController.update
**Plain English:** Only the article's author can update it; invalid data is rejected.
**Specification:**
  Given An article found by slug
  When  Current user is not owner
  Then  401 Unauthorized
  And   If model validations fail, 422 with errors; otherwise updated article returned
**Edge cases handled:** tagList is passed to update un-excepted (article_params includes tagList), unlike create; tags are not synced on update
**Suspected defect:** update passes tagList to Article.update and never calls sync_tags; may raise unknown attribute or ignore tag changes. Also non-owner gets 401 rather than 403.
**Confidence:** Medium — Should article update modify tags, and should non-owners get 403 instead of 401? Panel questioned fidelity: The core of the rule holds. 'update' (articles_controller.rb:37-47) calls 'owner?(@article)', which compares 'user_id' with '@current_user.id'. A non-owner gets 'render_unauthorized', which is a 401 with '{errors: 'Unauthorized'}'. If the update fails validation, the response is 422 with th…

### RULE-006: Login with email and password
**Category:** Validation
**Priority:** P0
**Source:** `app/controllers/authentication_controller.rb:4-13`
**Anchor:** AuthenticationController.login
**Plain English:** A user gets a token only when email exists and password matches.
**Specification:**
  Given Email and password parameters
  When  User is not found or password authentication fails
  Then  401 {error:'Unauthorized'}
  And   On success 200 with user data plus a signed token encoding user_id
**Parameters:** Token expiry is determined in JsonWebToken (not in scope)
**Edge cases handled:** Safe-navigation avoids error for unknown email; the same response for unknown email and wrong password
**Confidence:** High

### RULE-007: Token signature and expiry verification
**Category:** Validation
**Priority:** P0
**Source:** `app/controllers/concerns/json_web_token.rb:13-16`
**Anchor:** JsonWebToken.decode
**Plain English:** A presented token is accepted only if its signature matches the server secret and it has not expired. Otherwise it is rejected.
**Specification:**
  Given A token string is presented for authentication
  When  decode is called
  Then  JWT.decode verifies the signature with the secret key and checks the exp claim by default, and the claims are returned as an indifferent-access hash
  And   On a bad signature, an expired token or a malformed token, the JWT library raises an exception. This file does not rescue it, so rejection is left to the caller, which is outside the files read.
**Parameters:** verification: gem default (signature on, exp checked); algorithm restriction: none passed to decode
**Edge cases handled:** Only the payload (first element of the decoded result) is returned; the header is discarded; Keys can be read as strings or symbols
**Suspected defect:** No algorithm is passed to decode. The jwt gem's behavior then depends on its version, and the accepted algorithms are not pinned in this file.
**Confidence:** Medium — Which caller handles the JWT exceptions and what HTTP response does it return? Which jwt gem version is in use, and should the algorithm be pinned?

### RULE-008: User registration
**Category:** Validation
**Priority:** P0
**Source:** `app/controllers/users_controller.rb:8-16`
**Anchor:** UsersController.create
**Plain English:** Anyone can register with username, email, password, image, bio; invalid data is rejected.
**Specification:**
  Given user params
  When  Model validation fails
  Then  422 {errors}
  And   Success gives 201 with user
**Parameters:** Permitted: username, email, password, image, bio
**Edge cases handled:** Uniqueness/format rules are in the model (out of scope)
**Confidence:** High

### RULE-009: User requires username, email and password
**Category:** Validation
**Priority:** P0
**Source:** `app/models/user.rb:6-7`
**Anchor:** User
**Plain English:** A user needs a username, an email and a password, and the password is stored as a secure hash.
**Specification:**
  Given A user being saved
  When  username, email or password is blank
  Then  Validation fails and the user is not saved
**Parameters:** password storage: has_secure_password (bcrypt digest)
**Edge cases handled:** has_secure_password also requires password confirmation to match if one is given
**Suspected defect:** Requiring :password on every save means any later update of a loaded user (for example a profile edit) fails unless the password is resupplied. No minimum length or email format is enforced.
**Confidence:** Medium — Must users resupply their password to update their profile? Are there password length or email format requirements?

### RULE-010: Email and username unique on registration
**Category:** Validation
**Priority:** P0
**Source:** `app/models/user.rb:8-8`
**Anchor:** User
**Plain English:** Two accounts cannot share an email or a username.
**Specification:**
  Given A new user
  When  The email or username matches an existing user
  Then  Validation fails and the account is not created
**Edge cases handled:** Only on create, so an update can change an email or username to a taken value
**Suspected defect:** Uniqueness is not checked on update, so a profile edit can duplicate another user's email or username unless the database has a unique index (not visible here).
**Confidence:** Medium — Is there a database unique index on email and username to cover updates?

### RULE-011: Unique email
**Category:** Validation
**Priority:** P0
**Source:** `db/migrate/20221220075745_create_users.rb:14-14`
**Also cited:** db/schema.rb:70-70
**Anchor:** CreateUsers.change
**Plain English:** No two accounts may share the same email address.
**Specification:**
  Given a user with an email already exists
  When  another user is saved with the same email
  Then  the database rejects the write with a unique-index violation
**Parameters:** unique index on users.email
**Edge cases handled:** NULL emails are allowed at the database level. Case sensitivity depends on the database.
**Confidence:** High

### RULE-012: Article must belong to an author
**Category:** Validation
**Priority:** P0
**Source:** `db/migrate/20230104113934_create_articles.rb:8-8`
**Also cited:** db/schema.rb:74-74
**Anchor:** CreateArticles.change
**Plain English:** Every article must reference an existing user as its author.
**Specification:**
  Given an article is saved
  When  user_id is NULL or does not match an existing user
  Then  the database rejects the write with a NOT NULL or foreign-key violation
**Parameters:** articles.user_id NOT NULL with a foreign key to users
**Edge cases handled:** The foreign key has no cascade. Deleting a user who has articles is blocked.
**Confidence:** Medium — Re-cited after a wrong citation; confirm the behavior at db/schema.rb:74-74.

### RULE-013: Article lookup by slug without not-found handling
**Category:** Validation
**Priority:** P1
**Source:** `app/controllers/articles_controller.rb:71-73`
**Anchor:** ArticlesController.set_article!
**Plain English:** Article is loaded by slug for show, update, destroy, favorite, unfavorite.
**Specification:**
  Given Slug
  When  No article matches
  Then  @article is nil, causing NoMethodError (500)
**Suspected defect:** find_by_slug (non-bang) despite the '!' name; unknown slug yields an error rather than 404.
**Confidence:** High

### RULE-014: Article requires title, description and body
**Category:** Validation
**Priority:** P1
**Source:** `app/models/article.rb:4-4`
**Anchor:** Article
**Plain English:** An article cannot be saved unless it has a title, a description and a body.
**Specification:**
  Given An article being created or updated
  When  title, description or body is blank or missing
  Then  Validation fails and the record is not saved (the model adds an error for each missing field)
**Edge cases handled:** Applies on create and on update
**Confidence:** High

### RULE-015: Article title unique on creation
**Category:** Validation
**Priority:** P1
**Source:** `app/models/article.rb:5-5`
**Anchor:** Article
**Plain English:** No two articles can be created with the same title.
**Specification:**
  Given A new article
  When  Its title matches an existing article's title
  Then  Validation fails and the article is not created
**Edge cases handled:** Checked only on create, so an update can change the title to a duplicate
**Suspected defect:** Uniqueness is skipped on update. A renamed article can take another article's title. The slug is regenerated from the title on every save, so two articles can end up with the same slug.
**Confidence:** Medium — P0 demoted by the panel: Title uniqueness is a usability and URL-hygiene concern. A change would not create an audit or regulatory exposure.. Confirm the priority with an SME.

### RULE-016: Comment body required on creation
**Category:** Validation
**Priority:** P1
**Source:** `app/models/comment.rb:2-2`
**Anchor:** Comment
**Plain English:** A new comment must have text.
**Specification:**
  Given A new comment
  When  body is blank
  Then  Validation fails and the comment is not created
**Edge cases handled:** Checked only on create, so a comment could be updated to a blank body
**Confidence:** High

### RULE-017: Comment belongs to a user and an article
**Category:** Validation
**Priority:** P1
**Source:** `app/models/comment.rb:4-5`
**Anchor:** Comment
**Plain English:** Every comment must have an author and an article.
**Specification:**
  Given A comment being saved
  When  user or article is missing
  Then  Validation fails (belongs_to is required by default in Rails 5+ configs)
**Confidence:** Medium — Is belongs_to_required_by_default enabled in the app config? The models alone don't show it.

### RULE-018: Development fails loudly on pending migrations
**Category:** Validation
**Priority:** P1
**Source:** `config/environments/development.rb:51-51`
**Plain English:** A page load in development raises an error if migrations are pending.
**Specification:**
  Given Development with unapplied migrations
  When  A page is loaded
  Then  An error is raised, so the request is rejected until migrations are run
**Parameters:** active_record.migration_error=:page_load
**Edge cases handled:** None.
**Confidence:** High

### RULE-019: Unique username
**Category:** Validation
**Priority:** P1
**Source:** `db/migrate/20221220075745_create_users.rb:13-13`
**Also cited:** db/schema.rb:71-71
**Anchor:** CreateUsers.change
**Plain English:** No two users may share the same username.
**Specification:**
  Given a user with a username already exists
  When  another user is saved with the same username
  Then  the database rejects the write with a unique-index violation
  And   The match is exact as far as this file shows. Nothing here makes it case-insensitive.
**Parameters:** unique index on users.username
**Edge cases handled:** None handled explicitly. NULL usernames are allowed because the column has no NOT NULL constraint.
**Confidence:** High

### RULE-020: Unique tag name
**Category:** Validation
**Priority:** P1
**Source:** `db/migrate/20230105013511_create_tags.rb:9-9`
**Also cited:** db/schema.rb:59-59
**Anchor:** CreateTags.change
**Plain English:** Each tag name exists only once.
**Specification:**
  Given a tag with a given name exists
  When  another tag with the same name is saved
  Then  the database rejects the write with a unique-index violation
**Parameters:** unique index on tags.name
**Edge cases handled:** A NULL name is allowed.
**Confidence:** High

### RULE-021: Comment must belong to an article and an author
**Category:** Validation
**Priority:** P1
**Source:** `db/migrate/20230106035813_create_comments.rb:5-6`
**Also cited:** db/schema.rb:75-76
**Anchor:** CreateComments.change
**Plain English:** Every comment must attach to an existing article and an existing user.
**Specification:**
  Given a comment is saved
  When  article_id or user_id is NULL or references a missing record
  Then  the database rejects the write with a NOT NULL or foreign-key violation
**Parameters:** comments.article_id and comments.user_id are NOT NULL with foreign keys
**Edge cases handled:** The body is nullable. There is no cascade, so deleting an article or user that has comments is blocked at the database level.
**Confidence:** Medium — P0 demoted by the panel: These are referential-integrity constraints on comments. They are internal data hygiene. Authorization for comments is covered by the controller rule.. Confirm the priority with an SME.

### RULE-022: Article, tag and favourite join rows require both ids
**Category:** Validation
**Priority:** P1
**Source:** `db/schema.rb:26-36`
**Anchor:** create_table articles_tags / articles_users
**Plain English:** Tagging and favouriting store pairs of ids, and both ids are mandatory.
**Specification:**
  Given a join row
  When  either id is null
  Then  the database rejects the row
**Parameters:** articles_tags (article_id, tag_id) and articles_users (article_id, user_id), each NOT NULL
**Edge cases handled:** There are no foreign keys and no uniqueness on these tables, so duplicate pairs and orphaned ids are allowed. The articles_tags index at line 29 is built on quoted literal strings, not on the columns.
**Suspected defect:** The articles_tags index at line 29 appears to be a malformed expression index built on the literal strings ":article_id," and ":tag_id". It does not index the columns, so it gives no lookup benefit and no uniqueness.
**Confidence:** Medium — Should an article be allowed to carry the same tag, or be favourited by the same user, more than once? Was the articles_tags index meant to be a composite index on the two columns?

## Lifecycle

### RULE-023: Only the author may delete an article
**Category:** Lifecycle
**Priority:** P0
**Source:** `app/controllers/articles_controller.rb:49-55`
**Anchor:** ArticlesController.destroy
**Plain English:** Only the author can permanently delete an article.
**Specification:**
  Given An article found by slug
  When  Current user is owner
  Then  Article is destroyed (hard delete)
  And   Non-owner gets 401
**Edge cases handled:** Dependent cleanup of comments/favorites depends on model (not in scope)
**Confidence:** High

### RULE-024: Users delete only their own comments
**Category:** Lifecycle
**Priority:** P0
**Source:** `app/controllers/comments_controller.rb:18-20`
**Anchor:** CommentsController.destroy
**Plain English:** A user can delete only comments they authored.
**Specification:**
  Given Comment id
  When  Id is in the current user's comments
  Then  Comment destroyed
**Edge cases handled:** Another user's comment id raises RecordNotFound (likely 404) rather than an explicit rejection; the article is not checked against the comment
**Confidence:** Medium — Should the comment be required to belong to the article in the URL?

### RULE-025: Article creation with tag sync
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/controllers/articles_controller.rb:25-35`
**Anchor:** ArticlesController.create
**Plain English:** A logged-in user creates an article owned by them, and its tags are synced after a successful save.
**Specification:**
  Given Article params title, description, body, tagList
  When  Save succeeds
  Then  Tags are synchronized and the article is returned
  And   On validation failure 422 with errors and no tag sync
**Edge cases handled:** Missing :article key raises ParameterMissing
**Confidence:** High

### RULE-026: Favorite / unfavorite article
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/controllers/articles_controller.rb:57-67`
**Anchor:** ArticlesController.favorite/unfavorite
**Plain English:** A user can mark or unmark an article as a favorite.
**Specification:**
  Given Article by slug
  When  Favorite or unfavorite called
  Then  Model favorite/unfavorite is invoked for the current user and article returned
**Edge cases handled:** Idempotency lives in the model
**Confidence:** Medium — Does the model prevent duplicate favorites?

### RULE-027: Comment creation attributed to current user
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/controllers/comments_controller.rb:8-16`
**Anchor:** CommentsController.create
**Plain English:** A user adds a comment to an article, recorded under their id.
**Specification:**
  Given Article by slug and body
  When  Save succeeds
  Then  201 with comment
  And   Failure gives 422 with errors
**Parameters:** Only :body permitted; user_id forced to current user
**Confidence:** High

### RULE-028: Profile follow/unfollow
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/controllers/profiles_controller.rb:9-19`
**Anchor:** ProfilesController.follow/unfollow
**Plain English:** A user can follow or unfollow another user, and the profile is returned with the resulting following flag.
**Specification:**
  Given Authenticated user and target username
  When  follow/unfollow
  Then  Relationship changed and following flag computed from the model
**Edge cases handled:** Unknown username gives nil @user and error (500); no self-follow guard
**Suspected defect:** No handling of unknown user or self-follow.
**Confidence:** Medium — Is following oneself allowed?

### RULE-029: Update own account
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/controllers/users_controller.rb:18-24`
**Anchor:** UsersController.custom_update
**Plain English:** A logged-in user can update only their own account fields.
**Specification:**
  Given Authenticated user
  When  Update validation fails
  Then  422 with errors
  And   Success returns updated user
**Edge cases handled:** Password can be changed here with no current password check
**Confidence:** High

### RULE-030: Tag sync by name with find-or-create
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/article.rb:16-22`
**Anchor:** Article#sync_tags
**Plain English:** Tags named on an article are looked up by name and created if they don't exist, then attached to the article.
**Specification:**
  Given A list of tag names
  When  sync_tags is called
  Then  Each name is found or created as a Tag and appended to the article's tags
**Edge cases handled:** Creates tags that don't exist yet
**Suspected defect:** The method only appends tags and never removes existing ones. Calling it again with the same names can attach duplicate join rows, because there is no include? guard. Tag has no validation of name.
**Confidence:** Medium — Should updating an article replace its tag set, and should duplicate tag attachments be prevented?

### RULE-031: Favorite an article (idempotent)
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/article.rb:24-26`
**Anchor:** Article#favorite
**Plain English:** A user can favorite an article, and favoriting it again has no effect.
**Specification:**
  Given A user and an article
  When  The user favorites the article
  Then  The user is added to the article's favoriting users unless already included
**Edge cases handled:** Duplicate favorite is ignored
**Confidence:** High

### RULE-032: Unfavorite an article
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/article.rb:28-30`
**Anchor:** Article#unfavorite
**Plain English:** A user can remove their favorite from an article.
**Specification:**
  Given A user and an article
  When  The user unfavorites the article
  Then  The user is removed from the article's favoriting users
**Edge cases handled:** Deleting a user who is not in the list is a no-op
**Confidence:** High

### RULE-033: Deleting a user deletes their articles and comments
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/user.rb:22-23`
**Anchor:** User
**Plain English:** When a user is removed, all their articles and comments are removed too.
**Specification:**
  Given A user with articles and comments
  When  The user is destroyed
  Then  Their articles and comments are destroyed
**Parameters:** dependent: destroy
**Suspected defect:** Article has_many :comments with no dependent option, so comments left by other users on a destroyed article are not cleaned up. They could be orphaned or hit a foreign key error. Join rows for tags, favorites and follows are not handled explicitly here.
**Confidence:** Medium — P0 demoted by the panel: Lines 22-23 declare 'has_many :articles, dependent: :destroy' and 'has_many :comments, dependent: :destroy'. Destroying a User therefore loads each article and comment and destroys it, running callbacks. The rule's Given/When/Then and its 'dependent: destroy' parameter match this. The suspected defect also checks out. 'app/models/article.rb:8' has 'has_many :comments' wit…

### RULE-034: Follow and unfollow users
**Category:** Lifecycle
**Priority:** P1
**Source:** `app/models/user.rb:25-35`
**Anchor:** User#follow / User#unfollow / User#does_follow_another_user
**Plain English:** A user can follow or unfollow another user, and following twice has no effect.
**Specification:**
  Given Two users
  When  follow is called
  Then  The target is added to following unless already there. unfollow removes the target. does_follow_another_user reports membership.
**Parameters:** join table: followers (follower_id, following_id)
**Edge cases handled:** Duplicate follow ignored
**Suspected defect:** Nothing prevents a user from following themselves.
**Confidence:** Medium — Is self-following allowed?

### RULE-035: Production loads code once, up front, with no reloading
**Category:** Lifecycle
**Priority:** P1
**Source:** `config/environments/production.rb:7-13`
**Plain English:** In production, application code is loaded at boot and never reloaded.
**Specification:**
  Given Production
  When  The app boots
  Then  All code is eager loaded and class caching is on, so code changes need a restart
**Parameters:** cache_classes=true; eager_load=true
**Edge cases handled:** Rake tasks ignore eager_load, per the Rails behavior noted in the comment.
**Confidence:** High

### RULE-036: Article favorite/unfavorite toggling
**Category:** Lifecycle
**Priority:** P1
**Source:** `config/routes.rb:11-12`
**Anchor:** Rails.application.routes.draw
**Plain English:** A user favorites an article with POST and removes the favorite with DELETE, on the same slug path.
**Specification:**
  Given An article slug
  When  POST or DELETE /api/articles/:slug/favorite is called
  Then  articles#favorite or articles#unfavorite runs, creating or retiring the favorite
**Edge cases handled:** These routes are declared before the articles resource, so they take precedence
**Confidence:** Medium — What happens when a user favorites an article twice, or unfavorites one they never favorited?

### RULE-037: Follow/unfollow profile lifecycle
**Category:** Lifecycle
**Priority:** P1
**Source:** `config/routes.rb:19-23`
**Anchor:** Rails.application.routes.draw
**Plain English:** A user follows another user by POSTing to the profile's follow path and stops following by DELETE.
**Specification:**
  Given A username
  When  POST or DELETE /api/profiles/:username/follow is called
  Then  profiles#follow creates the follow relationship and profiles#unfollow removes it
**Edge cases handled:** The scope :profiles block does not add the /profiles prefix to the path, so ':username' is the only segment after /api/profiles
**Confidence:** Medium — Are self-follow and duplicate follow rejected in the controller or model?

### RULE-038: Follow relationship record
**Category:** Lifecycle
**Priority:** P1
**Source:** `db/migrate/20230103085447_create_join_table_followers.rb:3-11`
**Also cited:** db/schema.rb:48-53
**Anchor:** CreateJoinTableFollowers.change
**Plain English:** A user following another user is stored as a row linking a follower id to a following id.
**Specification:**
  Given a user follows another user
  When  the follow is recorded
  Then  a followers row is created with follower_id and following_id
  And   Unfollowing would delete the row. That logic is not in this file.
**Parameters:** index on follower_id, index on following_id
**Edge cases handled:** Both ids are explicitly nullable.
**Suspected defect:** The table has no foreign keys, no NOT NULL on either id, and no unique index on the pair. This allows duplicate follows, orphan rows, rows with NULL ids, and self-follows.; also Both ids are nullable and unconstrained, so duplicate follows, self-follows, null rows and orphaned rows are all possible unless the application prevents them.
**Confidence:** Medium — P0 demoted by the panel: The follow table is a social feature. Missing constraints cause data-quality issues, not compliance or financial risk.. Confirm the priority with an SME.

### RULE-039: Article-tag association
**Category:** Lifecycle
**Priority:** P1
**Source:** `db/migrate/20230105020019_create_join_table_articles_tags.rb:3-5`
**Anchor:** CreateJoinTableArticlesTags.change
**Plain English:** Articles and tags are linked many-to-many through a join table with no id column.
**Specification:**
  Given an article is tagged
  When  the link is recorded
  Then  a row with article_id and tag_id is inserted into articles_tags
**Parameters:** none
**Edge cases handled:** create_join_table makes both ids NOT NULL by default. There is no foreign key and no unique constraint, so duplicate links are possible.
**Suspected defect:** The index is declared as %i[:article_id, :tag_id]. Inside %i[] the colons and commas become part of the symbol names. The result is likely a single index on a column named like ':article_id,', which is a malformed definition that would fail or index a nonexistent column.
**Confidence:** Medium — Did this migration run successfully, and what does db/schema.rb show for the articles_tags index?

### RULE-040: Article favorites association
**Category:** Lifecycle
**Priority:** P1
**Source:** `db/migrate/20230105054435_create_join_table_articles_users.rb:3-5`
**Anchor:** CreateJoinTableArticlesUsers.change
**Plain English:** Users can favorite articles, recorded as a many-to-many join table between articles and users.
**Specification:**
  Given a user favorites an article
  When  the favorite is recorded
  Then  a row with article_id and user_id is inserted into articles_users
  And   Unfavoriting would delete the row. That logic is not in this file.
**Parameters:** non-unique composite index on (article_id, user_id)
**Edge cases handled:** Both columns are NOT NULL by default. There is no foreign key and no uniqueness, so duplicate favorites are possible.
**Confidence:** Low — Does articles_users represent favorites, and is a duplicate favorite blocked in the application? Only the table name supports this reading.

### RULE-041: Development reloads code and does not eager load
**Category:** Lifecycle
**Priority:** P2
**Source:** `config/environments/development.rb:9-12`
**Plain English:** In development, code changes take effect without a restart.
**Specification:**
  Given Development
  When  Code changes or the app boots
  Then  Code is reloaded on change and is not eager loaded at boot
**Parameters:** cache_classes=false; eager_load=false
**Edge cases handled:** None.
**Confidence:** High

### RULE-042: Created/updated timestamps
**Category:** Lifecycle
**Priority:** P2
**Source:** `db/migrate/20221220075745_create_users.rb:10-10`
**Anchor:** CreateUsers#change
**Plain English:** Users, articles, tags and comments record when they were created and last changed.
**Specification:**
  Given a record is created or updated
  When  it is persisted
  Then  created_at and updated_at are set automatically
**Parameters:** t.timestamps adds created_at and updated_at, both NOT NULL
**Edge cases handled:** The followers table and both join tables have no timestamps.
**Confidence:** High

### RULE-043: Schema defines no state or status fields
**Category:** Lifecycle
**Priority:** P2
**Source:** `db/schema.rb:13-77`
**Plain English:** There are no status columns or state machines. Records are only created, updated or deleted.
**Specification:**
  Given the full schema
  When  it is inspected
  Then  there is no published, draft or soft-delete field, so deletion is a hard delete
**Parameters:** schema version 2023_01_06_035813
**Edge cases handled:** Foreign keys prevent deleting parents that still have children.
**Confidence:** High

### RULE-044: Record timestamps
**Category:** Lifecycle
**Priority:** P2
**Source:** `db/schema.rb:20-69`
**Anchor:** create_table articles / comments / tags / users
**Plain English:** Articles, comments, tags and users record when they were created and last updated.
**Specification:**
  Given a record is created or updated
  When  it is saved
  Then  created_at and updated_at must be present
**Parameters:** datetime columns, NOT NULL, on articles, comments, tags and users
**Edge cases handled:** Followers and the join tables have no timestamps.
**Confidence:** Medium — Re-cited after a wrong citation; confirm the behavior at db/schema.rb:20-69.

### RULE-045: Seed demo users
**Category:** Lifecycle
**Priority:** P2
**Source:** `db/seeds.rb:1-5`
**Plain English:** Seeding creates three demo users, John, Steve and Jenna, with a shared password.
**Specification:**
  Given the seed script is run
  When  User.create is called with three attribute hashes
  Then  three users are created, each with the password "secret"
**Parameters:** usernames John, Steve, Jenna; emails john@email.com, steve@email.com, jenna@email.com; the same demo password for all three
**Edge cases handled:** User.create does not raise on failure. If a user fails validation or hits the unique index, it is silently skipped. Re-running the seed is not idempotent but is protected by the uniqueness rules.
**Suspected defect:** A shared, weak demo password is seeded. The password is a hard-coded credential and is not meant for production.
**Confidence:** High

## Policy

### RULE-046: Bearer token required for API access
**Category:** Policy
**Priority:** P0
**Source:** `app/controllers/application_controller.rb:4-18`
**Anchor:** ApplicationController.authorize_request
**Plain English:** Every request must carry a valid signed token that maps to an existing user, otherwise it is rejected.
**Specification:**
  Given A request to any controller that does not skip authorization
  When  The Authorization header token is missing/invalid (JWT::DecodeError) or the user id in it no longer exists
  Then  Respond 401 with {errors:'Unauthorized'}
  And   Otherwise the user becomes the current user
**Parameters:** Token is the last space-separated segment of the Authorization header (any scheme prefix accepted)
**Edge cases handled:** Missing header passes nil to decode; deleted user handled via RecordNotFound
**Confidence:** High

### RULE-047: Signing secret source
**Category:** Policy
**Priority:** P0
**Source:** `app/controllers/concerns/json_web_token.rb:6-6`
**Anchor:** JsonWebToken
**Plain English:** Tokens are signed and verified with the application's secret key base, so anyone holding that value can forge valid tokens.
**Specification:**
  Given The module is loaded
  When  the constant SECRET_KEY is set
  Then  it is the application's secret_key_base converted to a string
**Parameters:** SECRET_KEY: Rails secret_key_base (value not shown; masked ****)
**Edge cases handled:** If secret_key_base is nil, to_s gives an empty string, so tokens would be signed with an empty key and no error is raised
**Suspected defect:** A missing secret_key_base silently becomes an empty signing key. Rails.application.secrets is deprecated in newer Rails versions.
**Confidence:** Medium — Is secret_key_base always set in every environment? Is the same key also used for sessions, and should tokens have a separate key?

### RULE-048: Password stored as digest
**Category:** Policy
**Priority:** P0
**Source:** `db/migrate/20221220075745_create_users.rb:6-6`
**Also cited:** db/schema.rb:65-65
**Anchor:** CreateUsers.change
**Plain English:** Only a password digest is stored for a user, never a plaintext password column.
**Specification:**
  Given a user account
  When  credentials are persisted
  Then  only the password_digest string column holds the credential
**Parameters:** users.password_digest (string)
**Edge cases handled:** The column is nullable, so the database does not require a password.
**Confidence:** Medium — Is password presence enforced in the application layer, for example with has_secure_password? The migration does not enforce it. Also: Does the User model require a password through has_secure_password? The schema does not show it.

### RULE-049: Owner check helper
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/application_controller.rb:20-22`
**Anchor:** ApplicationController.owner?
**Plain English:** A record is owned by the current user if its user_id equals their id.
**Specification:**
  Given A record with user_id
  When  Ownership is checked
  Then  True only if user_id equals current user id
**Confidence:** High

### RULE-050: Feed of followed users' articles
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/articles_controller.rb:15-19`
**Anchor:** ArticlesController.feed
**Plain English:** The feed shows articles authored by users in the current user's 'followers' association, newest first.
**Specification:**
  Given Authenticated user
  When  Feed requested
  Then  Articles where author is in @current_user.followers
**Edge cases handled:** No pagination
**Suspected defect:** Uses 'followers' rather than the users the current user follows; may be inverted or the model may name it inversely.
**Confidence:** Low — Does User#followers hold the people the user follows or the people following the user?

### RULE-051: Article listing newest first with optional filters
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/articles_controller.rb:4-13`
**Anchor:** ArticlesController.index
**Plain English:** Articles are listed newest first, filterable by tag, author, favorited; paged only if both offset and limit are given.
**Specification:**
  Given Query params
  When  offset AND limit both present
  Then  Apply offset/limit; otherwise no paging (all articles)
  And   Tag, author, favorited filters applied when present
**Parameters:** Order created_at desc; no default or max limit
**Edge cases handled:** articlesCount is computed from the already paged relation
**Suspected defect:** Method name 'fitler_by_tag' is a typo; will fail unless the model defines the same typo. Paging is applied before filters. Count reflects page not total. Unbounded result when limit omitted.
**Confidence:** Medium — Should articlesCount be the total matching count, and should a default page limit exist?

### RULE-052: Comment list returns all comments
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/comments_controller.rb:4-6`
**Anchor:** CommentsController.index
**Plain English:** Comment listing returns every comment in the system, not just the article's.
**Specification:**
  Given An article slug
  When  Index is requested
  Then  All comments from all articles are returned
**Suspected defect:** Ignores @article; should be scoped to the article's comments.
**Confidence:** High

### RULE-053: Token expiry window
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/concerns/json_web_token.rb:8-11`
**Anchor:** JsonWebToken.encode
**Plain English:** Authentication tokens are issued with an expiry of 48 hours from issue unless the caller supplies a different expiry.
**Specification:**
  Given A payload is to be turned into an authentication token
  When  encode is called, with or without an explicit expiry
  Then  the payload's exp claim is set to the expiry time as integer epoch seconds (default now + 48 hours) and the payload is signed into a JWT
  And   the caller's payload hash is modified in place by adding the exp key
**Parameters:** defaultExpiry: 48.hours.from_now; exp format: integer Unix seconds (to_i truncates fractions); algorithm: gem default (JWT.encode with no algorithm given, HS256 in the jwt gem)
**Edge cases handled:** A caller-supplied exp overrides the 48-hour default; The payload is mutated, so the caller's hash gains an exp key
**Confidence:** Medium — P0 demoted by the panel: The cited lines match the rule. encode(payload, exp = 48.hours.from_now) sets payload[:exp] = exp.to_i, which is integer epoch seconds with fractions truncated. It then calls JWT.encode(payload, SECRET_KEY) with no algorithm argument, so the jwt gem default (HS256) applies. The default is evaluated at call time, so it is 48 hours from the call. The payload hash is mutated…

### RULE-054: Public endpoints exempt from authentication
**Category:** Policy
**Priority:** P1
**Source:** `app/controllers/tags_controller.rb:2-2`
**Anchor:** TagsController
**Plain English:** Login, tag listing, profile view and user registration do not require a token.
**Specification:**
  Given Requests to login, tags#index, profiles#show, users#create
  When  No token
  Then  Request is processed without authentication
**Edge cases handled:** Articles index/show and comments index have no skip, so they require a token
**Confidence:** Medium — Re-cited after a wrong citation; confirm the behavior at app/controllers/tags_controller.rb:2-2.

### RULE-055: Article filters by tag, author, favoriter
**Category:** Policy
**Priority:** P1
**Source:** `app/models/article.rb:12-14`
**Anchor:** Article (scopes)
**Plain English:** Article lists can be narrowed to a tag name, an author's username, or articles favorited by a given username.
**Specification:**
  Given A filter value
  When  The matching scope is applied
  Then  Only articles with an exact match on tags.name, users.username (author) or users.username (favoriter) are returned
**Edge cases handled:** Exact, case-sensitive matching depends on the database collation
**Suspected defect:** The tag scope is named 'fitler_by_tag' (typo). Callers that use 'filter_by_tag' would fail.
**Confidence:** Medium — Is fitler_by_tag called under that spelling anywhere, or is the typo a latent bug?

### RULE-056: User public representation limited to safe fields
**Category:** Policy
**Priority:** P1
**Source:** `app/models/user.rb:37-39`
**Anchor:** User#as_json
**Plain English:** When a user is serialized, only email, username, bio and image are exposed, so the password digest is never included.
**Specification:**
  Given A user
  When  The user is serialized
  Then  Output contains only email, username, bio and image
**Parameters:** allowed fields: email, username, bio, image
**Confidence:** High

### RULE-057: API-only request pipeline
**Category:** Policy
**Priority:** P1
**Source:** `config/application.rb:25-25`
**Anchor:** Realworld::Application
**Plain English:** The application serves only API responses and uses a reduced middleware stack, with no views, assets, session, cookie or flash handling by default.
**Specification:**
  Given The Rails app boots
  When  Requests are processed
  Then  Only API-suitable middleware is loaded, so session, cookie and flash middleware are absent unless added elsewhere
**Parameters:** config.api_only = true
**Confidence:** High

### RULE-058: Production hides detailed error reports
**Category:** Policy
**Priority:** P1
**Source:** `config/environments/production.rb:16-16`
**Plain English:** In production, end users never see full error reports with internal details.
**Specification:**
  Given The app runs in production
  When  A request raises an error
  Then  The generic error response is shown, not the full debug report
**Parameters:** consider_all_requests_local=false
**Edge cases handled:** None in this file. Development and test set the same flag to true.
**Confidence:** High

### RULE-059: Production static file serving is opt-in via environment variable
**Category:** Policy
**Priority:** P1
**Source:** `config/environments/production.rb:24-24`
**Plain English:** The app serves files from /public only if the deployer sets RAILS_SERVE_STATIC_FILES to a non-blank value.
**Specification:**
  Given Production
  When  RAILS_SERVE_STATIC_FILES is set and non-blank
  Then  Static file serving is on
  And   If it is unset or blank, serving is off and a front-end web server is expected to handle it
**Parameters:** ENV RAILS_SERVE_STATIC_FILES, tested with present?
**Edge cases handled:** A blank or whitespace-only value counts as not set.
**Confidence:** High

### RULE-060: Uploaded files stored on local disk in every environment
**Category:** Policy
**Priority:** P1
**Source:** `config/environments/production.rb:34-34`
**Plain English:** Production stores uploaded files on the local file system. Development uses the local service as well.
**Specification:**
  Given Production
  When  A file is uploaded through Active Storage
  Then  It is saved to the :local service defined in storage.yml
**Parameters:** active_storage.service=:local. Development sets the same at development.rb:34. Test uses :test at test.rb:37.
**Edge cases handled:** None.
**Confidence:** Medium — Is local-disk storage acceptable for production uploads, for example across multiple instances or redeploys?

### RULE-061: Production schema is not dumped after migrations
**Category:** Policy
**Priority:** P1
**Source:** `config/environments/production.rb:85-85`
**Plain English:** Running migrations in production does not rewrite the schema file.
**Specification:**
  Given Production
  When  A migration runs
  Then  db/schema.rb is not regenerated
**Parameters:** dump_schema_after_migration=false
**Edge cases handled:** None.
**Confidence:** High

### RULE-062: Test environment raises exceptions and disables CSRF and caching
**Category:** Policy
**Priority:** P1
**Source:** `config/environments/test.rb:26-34`
**Plain English:** In tests, exceptions surface directly, forgery protection is off, and nothing is cached.
**Specification:**
  Given Test environment
  When  Requests are made in tests
  Then  Exceptions are raised rather than rendered, CSRF checks are skipped, and the null cache store is used
**Parameters:** show_exceptions=false; allow_forgery_protection=false; perform_caching=false; cache_store=:null_store
**Edge cases handled:** None.
**Confidence:** High

### RULE-063: Test emails are captured and not delivered
**Category:** Policy
**Priority:** P1
**Source:** `config/environments/test.rb:44-44`
**Plain English:** Emails sent during tests are stored in memory and never go to real recipients.
**Specification:**
  Given Test environment
  When  A mail is sent
  Then  It is added to ActionMailer::Base.deliveries and is not sent
**Parameters:** delivery_method=:test
**Edge cases handled:** None.
**Confidence:** High

### RULE-064: Sensitive request parameters are masked in logs
**Category:** Policy
**Priority:** P1
**Source:** `config/initializers/filter_parameter_logging.rb:6-8`
**Plain English:** Request parameters whose names look like passwords, secrets, tokens, keys, encrypted values, salts, certificates, one-time passcodes or SSNs are redacted in application logs.
**Specification:**
  Given A request carries a parameter whose name contains one of the configured fragments
  When  The request parameters are written to the Rails log
  Then  The value is replaced with [FILTERED]
**Parameters:** filter_parameters fragments (partial name match): passw, secret, token, _key, crypt, salt, certificate, otp, ssn; Appended with += to any filters already configured
**Edge cases handled:** Matching is by substring on the parameter name, so 'passw' covers password and password_confirmation; Nested parameters are covered by the Rails filter's default behavior (framework behavior, not visible in this file)
**Confidence:** High

### RULE-065: Unprefixed duplicate resources (comments, tags, articles)
**Category:** Policy
**Priority:** P1
**Source:** `config/routes.rb:2-4`
**Anchor:** Rails.application.routes.draw
**Plain English:** Full CRUD routes for comments, tags and articles are also exposed outside the /api scope, with the article routes keyed by id rather than slug.
**Specification:**
  Given A client calls /comments, /tags or /articles
  When  The route matches
  Then  The standard seven resource actions are routed to the controllers, including create, update and destroy for tags and comments
**Edge cases handled:** The articles resource is declared again under /api with param :slug, so the two routes identify articles differently
**Suspected defect:** Unscoped full-CRUD resources for comments, tags and articles look like leftover generator output. They may expose write operations outside the /api namespace and may bypass the intended API contract.
**Confidence:** Medium — Are the unprefixed /comments, /tags and /articles routes intentionally public, and do their controllers enforce authorization?

### RULE-066: Public API route surface for auth, users and profiles
**Category:** Policy
**Priority:** P1
**Source:** `config/routes.rb:5-23`
**Anchor:** Rails.application.routes.draw
**Plain English:** Under /api the system exposes login, user show/create, current-user get and update, article favorite/unfavorite, comments, feed, and profile show/follow/unfollow.
**Specification:**
  Given A client calls /api/*
  When  The method and path match a declared route
  Then  The request is dispatched to the named controller action (authentication#login, users#show/create/custom_update/current, articles#favorite/unfavorite/feed, comments index/create/destroy, profiles#show/follow/unfollow)
**Parameters:** Articles are identified by :slug; Profiles are identified by :username; Users are limited to show and create
**Edge cases handled:** Unmatched routes fall through to Rails' default routing error (404); Authentication and authorization are not enforced in this file; they must be in the controllers, which were not read
**Confidence:** Medium — P0 demoted by the panel: The route map shows which endpoints exist, but it does not enforce any control. The controller-level rules cover authentication and authorization, so this is an API-design inventory.. Confirm the priority with an SME.

### RULE-067: Article slug lookup (non-unique)
**Category:** Policy
**Priority:** P1
**Source:** `db/migrate/20230104113934_create_articles.rb:13-13`
**Also cited:** db/schema.rb:22-22
**Anchor:** CreateArticles.change
**Plain English:** Articles are looked up by slug, but the slug is not unique at the database level.
**Specification:**
  Given two articles with the same slug
  When  they are saved
  Then  the database accepts both
**Parameters:** non-unique index on articles.slug
**Edge cases handled:** title, slug, description and body are all nullable.
**Suspected defect:** Duplicate slugs are possible, so slug-based lookup could be ambiguous unless the application enforces uniqueness.; also The slug index is not unique, so duplicate slugs are possible and lookups by slug could return the wrong article.
**Confidence:** Medium — Is slug uniqueness enforced in the application? What happens when two articles have the same title? Also: Is slug uniqueness enforced in application code, for example when two articles have the same title?

### RULE-068: Public profile always shows not following
**Category:** Policy
**Priority:** P2
**Source:** `app/controllers/profiles_controller.rb:5-7`
**Anchor:** ProfilesController.show
**Plain English:** Viewing a profile is public and always reports following=false.
**Specification:**
  Given A username
  When  Profile shown
  Then  following is false, even for an authenticated follower
**Suspected defect:** Skip of auth means current user is never loaded, so the following status is never reported.
**Confidence:** High

### RULE-069: Tag listing
**Category:** Policy
**Priority:** P2
**Source:** `app/controllers/tags_controller.rb:4-6`
**Anchor:** TagsController.index
**Plain English:** Anyone can list all tag names.
**Specification:**
  Given Any request
  When  Tags requested
  Then  Array of all tag names
**Confidence:** High

### RULE-070: Default sender address for outgoing email
**Category:** Policy
**Priority:** P2
**Source:** `app/mailers/application_mailer.rb:2-2`
**Anchor:** ApplicationMailer
**Plain English:** Every email sent by a mailer that inherits from ApplicationMailer shows the same sender address unless the mailer overrides it.
**Specification:**
  Given A mailer class inherits from ApplicationMailer and does not set its own from address
  When  An email is built from that mailer
  Then  The From header is set to the placeholder address from@example.com
**Parameters:** from: from@example.com (Rails generator placeholder)
**Edge cases handled:** A subclass or an individual mail call can override the default from address.
**Suspected defect:** The sender is the unmodified Rails scaffold placeholder, so real emails would go out from a non-existent example.com address. This file defines no mailer actions, so the placeholder may never be used.
**Confidence:** Medium — Does the application send any email? If so, what sender address should be used? Is from@example.com meant to be replaced before release?

### RULE-071: Shared mailer layout
**Category:** Policy
**Priority:** P2
**Source:** `app/mailers/application_mailer.rb:3-3`
**Anchor:** ApplicationMailer
**Plain English:** Emails from this application are rendered inside a common layout named 'mailer'.
**Specification:**
  Given A mailer inherits from ApplicationMailer
  When  The email body is rendered
  Then  The 'mailer' layout (in app/views/layouts) wraps the content
**Parameters:** layout: mailer
**Confidence:** High

### RULE-072: Rails 7.0 framework defaults
**Category:** Policy
**Priority:** P2
**Source:** `config/application.rb:12-12`
**Anchor:** Realworld::Application
**Plain English:** Framework behavior follows the Rails 7.0 defaults.
**Specification:**
  Given The app is configured
  When  It boots
  Then  Rails 7.0 default settings apply unless overridden in the environment files
**Parameters:** load_defaults 7.0
**Confidence:** High

### RULE-073: Development shows full errors and server timing
**Category:** Policy
**Priority:** P2
**Source:** `config/environments/development.rb:15-18`
**Plain English:** Developers see full error reports and Server-Timing headers.
**Specification:**
  Given Development
  When  A request is handled
  Then  Detailed error pages and Server-Timing headers are shown
**Parameters:** consider_all_requests_local=true; server_timing=true
**Edge cases handled:** None.
**Confidence:** High

### RULE-074: Development caching is toggled by a marker file
**Category:** Policy
**Priority:** P2
**Source:** `config/environments/development.rb:22-31`
**Plain English:** Caching in development is on only if tmp/caching-dev.txt exists.
**Specification:**
  Given Development
  When  tmp/caching-dev.txt exists
  Then  A memory store cache is used, and static files are served with Cache-Control public, max-age=2 days (2*86400 = 172800 s)
  And   If the file is absent, controller caching is off and a null store is used
**Parameters:** max-age = 2.days.to_i = 172800 s; marker file tmp/caching-dev.txt
**Edge cases handled:** The marker file is checked once, at boot.
**Confidence:** High

### RULE-075: Development mailer errors ignored; deprecations logged but disallowed list empty
**Category:** Policy
**Priority:** P2
**Source:** `config/environments/development.rb:37-48`
**Plain English:** Mail delivery failures are not raised in development. Deprecations are logged, and the list of deprecations that would raise is empty.
**Specification:**
  Given Development
  When  A mail delivery fails or a deprecation fires
  Then  No error is raised for mail, and the deprecation is logged
**Parameters:** raise_delivery_errors=false; deprecation=:log; disallowed_deprecation=:raise; disallowed_deprecation_warnings=[]
**Edge cases handled:** With an empty disallowed list, the :raise setting has no effect.
**Confidence:** High

### RULE-076: Production log level and request tagging
**Category:** Policy
**Priority:** P2
**Source:** `config/environments/production.rb:46-49`
**Plain English:** Production logs at info level and tags each line with the request ID.
**Specification:**
  Given Production
  When  The app writes log lines
  Then  Only info and higher are logged, each tagged with the request_id
**Parameters:** log_level=:info; log_tags=[:request_id]
**Edge cases handled:** None.
**Confidence:** High

### RULE-077: Production locale fallback and mailer caching
**Category:** Policy
**Priority:** P2
**Source:** `config/environments/production.rb:58-66`
**Plain English:** Missing translations fall back to the default locale, and mailer caching is off.
**Specification:**
  Given Production
  When  A translation is missing, or a mailer renders
  Then  The default-locale text is used, and mailer fragment caching is not used
**Parameters:** i18n.fallbacks=true; action_mailer.perform_caching=false
**Edge cases handled:** None.
**Confidence:** High

### RULE-078: Production suppresses deprecation reports and uses full log formatter
**Category:** Policy
**Priority:** P2
**Source:** `config/environments/production.rb:69-72`
**Plain English:** Deprecation warnings are not reported, and log lines keep the PID and timestamp.
**Specification:**
  Given Production
  When  Deprecated APIs are used or log lines are written
  Then  No deprecation is reported, and lines use the standard Logger::Formatter
**Parameters:** report_deprecations=false
**Edge cases handled:** None.
**Confidence:** High

### RULE-079: Production logs to stdout when requested
**Category:** Policy
**Priority:** P2
**Source:** `config/environments/production.rb:78-82`
**Plain English:** If RAILS_LOG_TO_STDOUT is set, logs go to standard output with tagging.
**Specification:**
  Given Production
  When  RAILS_LOG_TO_STDOUT is non-blank
  Then  The logger writes to STDOUT with the default formatter and tagged logging
**Parameters:** ENV RAILS_LOG_TO_STDOUT
**Edge cases handled:** If it is unset, the default file logger is used.
**Confidence:** High

### RULE-080: Test eager loading only in CI
**Category:** Policy
**Priority:** P2
**Source:** `config/environments/test.rb:17-17`
**Plain English:** The whole app is eager loaded in tests only when the CI variable is set.
**Specification:**
  Given Test environment
  When  ENV CI is non-blank
  Then  eager_load is true
  And   Otherwise it is false
**Parameters:** ENV CI
**Edge cases handled:** None.
**Confidence:** High

### RULE-081: Test deprecations go to stderr
**Category:** Policy
**Priority:** P2
**Source:** `config/environments/test.rb:47-53`
**Plain English:** Deprecation warnings print to stderr in tests, and the disallowed list is empty.
**Specification:**
  Given Test environment
  When  A deprecation fires
  Then  It is printed to stderr and is not raised
**Parameters:** deprecation=:stderr; disallowed_deprecation_warnings=[]
**Edge cases handled:** With an empty disallowed list, the :raise setting has no effect.
**Confidence:** High

### RULE-082: Development worker timeout
**Category:** Policy
**Priority:** P2
**Source:** `config/puma.rb:14-14`
**Plain English:** In development, a worker may run for up to an hour before Puma terminates it.
**Specification:**
  Given RAILS_ENV is development, or unset (which defaults to development)
  When  A worker is unresponsive
  Then  It is terminated after 3600 seconds
**Parameters:** worker_timeout = 3600 seconds (1 hour)
**Edge cases handled:** Not applied in other environments, so Puma's default timeout applies there
**Confidence:** High

### RULE-083: Listening port, environment and pidfile defaults
**Category:** Policy
**Priority:** P2
**Source:** `config/puma.rb:18-25`
**Plain English:** The server listens on port 3000 in the development environment by default, and writes its PID to tmp/pids/server.pid.
**Specification:**
  Given PORT, RAILS_ENV and PIDFILE are unset
  When  Puma starts
  Then  It uses port 3000, environment development, and pidfile tmp/pids/server.pid
**Parameters:** PORT=3000; RAILS_ENV=development; PIDFILE=tmp/pids/server.pid
**Edge cases handled:** A missing RAILS_ENV silently runs the server as development, which is risky in production deployments
**Confidence:** High

### RULE-084: Server concurrency limits
**Category:** Policy
**Priority:** P2
**Source:** `config/puma.rb:7-9`
**Plain English:** The server handles requests in a thread pool of 5 threads by default, which can be overridden by environment variables.
**Specification:**
  Given Puma starts
  When  RAILS_MAX_THREADS or RAILS_MIN_THREADS is unset
  Then  Max threads is 5 and min threads equals max threads
**Parameters:** RAILS_MAX_THREADS default 5; RAILS_MIN_THREADS default = max
**Edge cases handled:** ENV values are strings and are not validated or range-checked
**Confidence:** High

### RULE-085: Optional profile image and bio
**Category:** Policy
**Priority:** P2
**Source:** `db/migrate/20221220075745_create_users.rb:15-16`
**Anchor:** CreateUsers.change
**Plain English:** A user profile may omit its image and bio.
**Specification:**
  Given a new or updated user
  When  image or bio is empty
  Then  the record is still accepted
**Parameters:** image and bio are nullable
**Edge cases handled:** These calls are redundant, because columns are nullable by default.
**Confidence:** High

## Rules requiring SME confirmation

- **RULE-001** (Medium): P0 demoted by the panel: Slug generation is presentation and URL behavior. It can break links but has no compliance or financial impact.. Confirm the priority with an SME.
- **RULE-002** (Medium): Is it intended that an article's author email is returned to every reader?
- **RULE-003** (Medium): Should 'following' mean the viewer follows the comment author? The code checks the opposite direction.
- **RULE-005** (Medium): Should article update modify tags, and should non-owners get 403 instead of 401? Panel questioned fidelity: The core of the rule holds. 'update' (articles_controller.rb:37-47) calls 'owner?(@article)', which compares 'user_id' with '@current_user.id'. A non-owner gets 'render_unauthorized', which is a 401 with '{errors: 'Unauthorized'}'. If the update fails validation, the response is 422 with th…
- **RULE-007** (Medium): Which caller handles the JWT exceptions and what HTTP response does it return? Which jwt gem version is in use, and should the algorithm be pinned?
- **RULE-009** (Medium): Must users resupply their password to update their profile? Are there password length or email format requirements?
- **RULE-010** (Medium): Is there a database unique index on email and username to cover updates?
- **RULE-012** (Medium): Re-cited after a wrong citation; confirm the behavior at db/schema.rb:74-74.
- **RULE-015** (Medium): P0 demoted by the panel: Title uniqueness is a usability and URL-hygiene concern. A change would not create an audit or regulatory exposure.. Confirm the priority with an SME.
- **RULE-017** (Medium): Is belongs_to_required_by_default enabled in the app config? The models alone don't show it.
- **RULE-021** (Medium): P0 demoted by the panel: These are referential-integrity constraints on comments. They are internal data hygiene. Authorization for comments is covered by the controller rule.. Confirm the priority with an SME.
- **RULE-022** (Medium): Should an article be allowed to carry the same tag, or be favourited by the same user, more than once? Was the articles_tags index meant to be a composite index on the two columns?
- **RULE-024** (Medium): Should the comment be required to belong to the article in the URL?
- **RULE-026** (Medium): Does the model prevent duplicate favorites?
- **RULE-028** (Medium): Is following oneself allowed?
- **RULE-030** (Medium): Should updating an article replace its tag set, and should duplicate tag attachments be prevented?
- **RULE-033** (Medium): P0 demoted by the panel: Lines 22-23 declare 'has_many :articles, dependent: :destroy' and 'has_many :comments, dependent: :destroy'. Destroying a User therefore loads each article and comment and destroys it, running callbacks. The rule's Given/When/Then and its 'dependent: destroy' parameter match this. The suspected defect also checks out. 'app/models/article.rb:8' has 'has_many :comments' wit…
- **RULE-034** (Medium): Is self-following allowed?
- **RULE-036** (Medium): What happens when a user favorites an article twice, or unfavorites one they never favorited?
- **RULE-037** (Medium): Are self-follow and duplicate follow rejected in the controller or model?
- **RULE-038** (Medium): P0 demoted by the panel: The follow table is a social feature. Missing constraints cause data-quality issues, not compliance or financial risk.. Confirm the priority with an SME.
- **RULE-039** (Medium): Did this migration run successfully, and what does db/schema.rb show for the articles_tags index?
- **RULE-040** (Low): Does articles_users represent favorites, and is a duplicate favorite blocked in the application? Only the table name supports this reading.
- **RULE-044** (Medium): Re-cited after a wrong citation; confirm the behavior at db/schema.rb:20-69.
- **RULE-047** (Medium): Is secret_key_base always set in every environment? Is the same key also used for sessions, and should tokens have a separate key?
- **RULE-048** (Medium): Is password presence enforced in the application layer, for example with has_secure_password? The migration does not enforce it. Also: Does the User model require a password through has_secure_password? The schema does not show it.
- **RULE-050** (Low): Does User#followers hold the people the user follows or the people following the user?
- **RULE-051** (Medium): Should articlesCount be the total matching count, and should a default page limit exist?
- **RULE-053** (Medium): P0 demoted by the panel: The cited lines match the rule. encode(payload, exp = 48.hours.from_now) sets payload[:exp] = exp.to_i, which is integer epoch seconds with fractions truncated. It then calls JWT.encode(payload, SECRET_KEY) with no algorithm argument, so the jwt gem default (HS256) applies. The default is evaluated at call time, so it is 48 hours from the call. The payload hash is mutated…
- **RULE-054** (Medium): Re-cited after a wrong citation; confirm the behavior at app/controllers/tags_controller.rb:2-2.
- **RULE-055** (Medium): Is fitler_by_tag called under that spelling anywhere, or is the typo a latent bug?
- **RULE-060** (Medium): Is local-disk storage acceptable for production uploads, for example across multiple instances or redeploys?
- **RULE-065** (Medium): Are the unprefixed /comments, /tags and /articles routes intentionally public, and do their controllers enforce authorization?
- **RULE-066** (Medium): P0 demoted by the panel: The route map shows which endpoints exist, but it does not enforce any control. The controller-level rules cover authentication and authorization, so this is an API-design inventory.. Confirm the priority with an SME.
- **RULE-067** (Medium): Is slug uniqueness enforced in the application? What happens when two articles have the same title? Also: Is slug uniqueness enforced in application code, for example when two articles have the same title?
- **RULE-070** (Medium): Does the application send any email? If so, what sender address should be used? Is from@example.com meant to be replaced before release?

## Rules folded into another

These rules described the same behavior as another rule in a different place, so they were merged into it (the kept rule lists their locations under the citation):

- Unique username (db/schema.rb:71-71) into Unique username
- Unique user email (db/schema.rb:70-70) into Unique email
- Article must have an author (db/schema.rb:74-74) into Article must belong to an author
- Comment must have an article and an author (db/schema.rb:75-76) into Comment must belong to an article and an author
- Unique tag name (db/schema.rb:59-59) into Unique tag name
- Password stored as digest (db/schema.rb:65-65) into Password stored as digest
- Article slug lookup (db/schema.rb:22-22) into Article slug lookup (non-unique)
- Follow relationship storage (db/schema.rb:48-53) into Follow relationship record
