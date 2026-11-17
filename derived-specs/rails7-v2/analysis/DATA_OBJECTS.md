# Data Objects — ruby-on-rails-realworld-example-app

## users
Source: `db/schema.rb:62-72`

| Field | Type | Note |
|---|---|---|
| id | integer (primary key) |  |
| username | string | unique index |
| email | string | unique index |
| password_digest | string | password digest only; no value shown |
| image | string | optional |
| bio | text | optional |
| created_at | datetime |  |
| updated_at | datetime |  |

Used by: Login with email and password, User registration, Current user view and self-update, Profile view, follow and unfollow, User required fields, User email and username unique on create, User JSON exposes only public profile fields, User deletion cascades, Unique username, Unique email, Optional profile image and bio, Password stored as a digest, Login endpoint, User registration and profile lookup; only show and create, Current user read and update, Profile view and follow/unfollow, Seed demo users, Cascading deletion is not defined for users and articles, Record creation and update timestamps, Token signing with the application secret, Token verification on decode, Bearer token required for protected endpoints

## articles
Source: `db/schema.rb:14-24`

| Field | Type | Note |
|---|---|---|
| id | integer (primary key) |  |
| title | string |  |
| slug | string | indexed, not unique; derived from title |
| description | string |  |
| body | text |  |
| user_id | integer | NOT NULL, foreign key to users (author) |
| created_at | datetime |  |
| updated_at | datetime |  |

Used by: Public article listing with filters and pagination, Feed of followed users' articles, Create article with tags, Only author may update article, Only author may delete article, Article lookup by slug, Ownership check helper, Article required fields, Article title unique on creation, Slug derived from title, Article JSON representation with favorites, Article filter scopes, Public unscoped CRUD exposure for comments, tags, articles, Slug-keyed articles with nested comments and feed, Referential integrity for articles and comments, Article belongs to a required author, Article slug lookup index (not unique), Record creation and update timestamps, Cascading deletion is not defined for users and articles

## comments
Source: `db/schema.rb:38-46`

| Field | Type | Note |
|---|---|---|
| id | integer (primary key) |  |
| body | text |  |
| article_id | integer | NOT NULL, foreign key to articles |
| user_id | integer | NOT NULL, foreign key to users |
| created_at | datetime |  |
| updated_at | datetime |  |

Used by: Comment creation attributed to current user, Comment deletion limited to own comments, Comment listing returns all comments, Comment body required on create, Comment belongs to user and article, Comment JSON with author following flag, Public unscoped CRUD exposure for comments, tags, articles, Referential integrity for articles and comments, Comment requires an article and an author, Ownership check helper, Record creation and update timestamps

## tags
Source: `db/schema.rb:55-60`

| Field | Type | Note |
|---|---|---|
| id | integer (primary key) |  |
| name | string | unique index |
| created_at | datetime |  |
| updated_at | datetime |  |

Used by: Create article with tags, Tag sync by find-or-create, Tag listing, Unique tag name, Public unscoped CRUD exposure for comments, tags, articles, Public article listing with filters and pagination, Article filter scopes, Record creation and update timestamps

## followers
Source: `db/schema.rb:48-53`

| Field | Type | Note |
|---|---|---|
| id | integer (primary key) |  |
| follower_id | integer | user who follows; indexed, nullable, no FK |
| following_id | integer | user being followed; indexed, nullable, no FK |

Used by: Follow relationship record, Follow user idempotent, Unfollow user, Follow check, Profile view, follow and unfollow, Profile view and follow/unfollow, Feed of followed users' articles, Comment JSON with author following flag

## articles_tags
Source: `db/schema.rb:26-30`

| Field | Type | Note |
|---|---|---|
| article_id | integer | NOT NULL |
| tag_id | integer | NOT NULL |

Used by: Article-tag association, Create article with tags, Tag sync by find-or-create, Article filter scopes, Public article listing with filters and pagination

## articles_users
Source: `db/schema.rb:32-36`

| Field | Type | Note |
|---|---|---|
| article_id | integer | NOT NULL |
| user_id | integer | NOT NULL; user who favorited |

Used by: Article favorites (article-user association), Favorite and unfavorite article, Favorite article idempotent, Unfavorite article, Article favorite and unfavorite, Article JSON representation with favorites, Article filter scopes, Public article listing with filters and pagination
