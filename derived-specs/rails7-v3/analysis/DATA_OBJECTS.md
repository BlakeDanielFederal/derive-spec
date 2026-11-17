# Data Objects — ruby-on-rails-realworld-example-app

## users
Source: `db/schema.rb:62-72`

| Field | Type | Note |
|---|---|---|
| id | integer (primary key) |  |
| username | string | unique index |
| email | string | unique index |
| password_digest | string | password digest only (has_secure_password); value not shown |
| image | string |  |
| bio | text |  |
| created_at | datetime, not null |  |
| updated_at | datetime, not null |  |

Used by: Login with email and password, Token lifetime, Unauthenticated sign-up, User required fields and uniqueness, Update own profile, Current user view, Public user serialization, Follow a user, Unfollow a user, Profile lookup and follow endpoints, Cascade deletion of user content, User and follower schema constraints, Article belongs to an author, Passwords stored only as a digest, Articles, comments and the users who own them are required and enforced, Seed demo users, Bearer token required on protected endpoints, Resource ownership check, Application models share one abstract base, Comment JSON hides ids and adds author and following flag

## articles
Source: `db/schema.rb:14-24`

| Field | Type | Note |
|---|---|---|
| id | integer (primary key) |  |
| title | string | nullable at DB level |
| slug | string | indexed, not unique; nullable |
| description | string |  |
| body | text |  |
| user_id | integer, not null, FK to users |  |
| created_at | datetime, not null |  |
| updated_at | datetime, not null |  |

Used by: Article requires title, description, body, Article title unique on create, Slug derived from title, Article belongs to an author, Tags are find-or-create and attached, Only the owner can update an article, Only the owner can delete an article, Favorite an article idempotently, Unfavorite an article, Favorites count and favorited flag, Article listing, newest first, with filters, Feed of followed users' articles, Article lookup by slug, Article must exist for comment actions, Cascade deletion of user content, Articles, comments and the users who own them are required and enforced, Articles have no required title, slug or body at the DB level, Resource ownership check, Application models share one abstract base, Unscoped duplicate resource routes, Seed demo users

## comments
Source: `db/schema.rb:38-46`

| Field | Type | Note |
|---|---|---|
| id | integer (primary key) |  |
| body | text |  |
| article_id | integer, not null, FK to articles |  |
| user_id | integer, not null, FK to users |  |
| created_at | datetime, not null |  |
| updated_at | datetime, not null |  |

Used by: Comment creation reject path, Comment authorship stamped from the current user, Article must exist for comment actions, Only the author can delete a comment, Comment listing is unscoped, Comment JSON hides ids and adds author and following flag, Comment record lifecycle and timestamps, Cascade deletion of user content, Articles, comments and the users who own them are required and enforced, Resource ownership check, Application models share one abstract base, Unscoped duplicate resource routes

## tags
Source: `db/schema.rb:55-60`

| Field | Type | Note |
|---|---|---|
| id | integer (primary key) |  |
| name | string | unique index |
| created_at | datetime, not null |  |
| updated_at | datetime, not null |  |

Used by: Tags are find-or-create and attached, Tag list is public, Tag names are unique, Application models share one abstract base

## articles_tags
Source: `db/schema.rb:26-30`

| Field | Type | Note |
|---|---|---|
| article_id | integer, not null |  |
| tag_id | integer, not null |  |

Used by: Tags are find-or-create and attached, Article-tag association has a malformed index

## articles_users
Source: `db/schema.rb:32-36`

| Field | Type | Note |
|---|---|---|
| article_id | integer, not null |  |
| user_id | integer, not null | user who favorited |

Used by: Favorite an article idempotently, Unfavorite an article, Favorites count and favorited flag, Favorites are a join table with no uniqueness

## followers
Source: `db/schema.rb:48-53`

| Field | Type | Note |
|---|---|---|
| id | integer (primary key) |  |
| follower_id | integer, nullable |  |
| following_id | integer, nullable |  |

Used by: Follow a user, Unfollow a user, Profile lookup and follow endpoints, Follow relationship record, User and follower schema constraints, Feed of followed users' articles, Cascade deletion of user content
