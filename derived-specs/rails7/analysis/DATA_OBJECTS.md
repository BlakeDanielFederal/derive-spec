# Data Objects — ruby-on-rails-realworld-example-app

## articles (Article)
Source: `db/schema.rb:14-24`

| Field | Type | Note |
|---|---|---|
| title | string |  |
| slug | string | indexed, not unique; derived from title on save |
| description | string |  |
| body | text |  |
| user_id | integer | not null, FK to users |
| created_at | datetime |  |
| updated_at | datetime |  |

Used by: Only the author may edit an article, Only the author may delete an article, Article creation with tag sync, Article listing newest first with optional filters, Feed of followed users' articles, Favorite / unfavorite article, Article lookup by slug without not-found handling, Article requires title, description and body, Article title unique on creation, Slug derived from title on every save, Tag sync by name with find-or-create, Favorite an article (idempotent), Unfavorite an article, Article filters by tag, author, favoriter, Article representation with favorites and tags, Article must belong to an author, Article slug lookup (non-unique), Article-tag association, Article favorites association, Deleting a user deletes their articles and comments, Article favorite/unfavorite toggling, Record timestamps, Created/updated timestamps, Comment must belong to an article and an author, Schema defines no state or status fields, Owner check helper, Comment creation attributed to current user

## users (User)
Source: `db/schema.rb:62-72`

| Field | Type | Note |
|---|---|---|
| username | string | unique index |
| email | string | unique index |
| password_digest | string | credential digest, value not shown |
| image | string | optional |
| bio | text | optional |
| created_at | datetime |  |
| updated_at | datetime |  |

Used by: Login with email and password, Bearer token required for API access, Owner check helper, Profile follow/unfollow, Public profile always shows not following, User registration, Update own account, User requires username, email and password, Email and username unique on registration, Follow and unfollow users, Deleting a user deletes their articles and comments, User public representation limited to safe fields, Follow/unfollow profile lifecycle, Unique username, Unique email, Password stored as digest, Optional profile image and bio, Record timestamps, Created/updated timestamps, Favorite / unfavorite article, Article favorites association, Feed of followed users' articles, Comment representation with author following flag, Article must belong to an author, Comment belongs to a user and an article, Token signature and expiry verification, Public endpoints exempt from authentication, Schema defines no state or status fields, Seed demo users

## comments (Comment)
Source: `db/schema.rb:38-46`

| Field | Type | Note |
|---|---|---|
| body | text | required on create |
| article_id | integer | not null, FK to articles |
| user_id | integer | not null, FK to users |
| created_at | datetime |  |
| updated_at | datetime |  |

Used by: Comment creation attributed to current user, Users delete only their own comments, Comment list returns all comments, Comment body required on creation, Comment belongs to a user and an article, Comment representation with author following flag, Comment must belong to an article and an author, Deleting a user deletes their articles and comments, Record timestamps, Created/updated timestamps, Unprefixed duplicate resources (comments, tags, articles)

## tags (Tag)
Source: `db/schema.rb:55-60`

| Field | Type | Note |
|---|---|---|
| name | string | unique index |
| created_at | datetime |  |
| updated_at | datetime |  |

Used by: Tag listing, Tag sync by name with find-or-create, Unique tag name, Article-tag association, Article filters by tag, author, favoriter, Article representation with favorites and tags, Article creation with tag sync, Record timestamps, Created/updated timestamps

## articles_tags
Source: `db/schema.rb:26-30`

| Field | Type | Note |
|---|---|---|
| article_id | integer | not null |
| tag_id | integer | not null |

Used by: Article-tag association, Article, tag and favourite join rows require both ids, Tag sync by name with find-or-create, Article filters by tag, author, favoriter, Article creation with tag sync

## articles_users
Source: `db/schema.rb:32-36`

| Field | Type | Note |
|---|---|---|
| article_id | integer | not null |
| user_id | integer | not null; the favoriting user |

Used by: Article favorites association, Article, tag and favourite join rows require both ids, Favorite an article (idempotent), Unfavorite an article, Favorite / unfavorite article, Article favorite/unfavorite toggling, Article filters by tag, author, favoriter, Article representation with favorites and tags

## followers
Source: `db/schema.rb:48-53`

| Field | Type | Note |
|---|---|---|
| follower_id | integer | nullable, user id of follower |
| following_id | integer | nullable, user id being followed |

Used by: Follow relationship record, Profile follow/unfollow, Follow and unfollow users, Follow/unfollow profile lifecycle, Feed of followed users' articles, Comment representation with author following flag, Public profile always shows not following
