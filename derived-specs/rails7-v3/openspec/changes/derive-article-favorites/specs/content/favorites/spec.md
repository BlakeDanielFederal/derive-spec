# Spec Delta

## Purpose

Defines how users favorite and unfavorite articles and how the favorites count and per-viewer favorited flag are reported on an article. Relied on by clients that display and toggle article engagement.

## ADDED Requirements

### Requirement: Favorite an article idempotently (RULE-018)
The system SHALL add the current user to the article's set of favoriting users unless that user is already included. Any authenticated user, including the article's author, MUST be able to favorite an article.

**Legacy**: RULE-018 — `app/models/article.rb:24-26` in `Article#favorite`

#### Scenario: First-time favorite
- **WHEN** an authenticated user who has not favorited an article favorites it
- **THEN** the user is added to the article's favoriting users

#### Scenario: Repeated favorite
- **WHEN** a user who has already favorited an article favorites it again
- **THEN** the user appears in the article's favoriting users exactly once

#### Scenario: Author favorites own article
- **WHEN** the author of an article favorites that article
- **THEN** the author is added to the article's favoriting users

### Requirement: Unfavorite an article (RULE-019)
The system SHALL remove the user from the article's favoriting users when the user unfavorites the article. Unfavoriting an article the user never favorited MUST be harmless and cause no error.

**Legacy**: RULE-019 — `app/models/article.rb:28-30` in `Article#unfavorite`

#### Scenario: Unfavorite a favorited article
- **WHEN** a user who has favorited an article unfavorites it
- **THEN** the user is no longer among the article's favoriting users

#### Scenario: Unfavorite a never-favorited article
- **WHEN** a user who never favorited an article unfavorites it
- **THEN** no error occurs and the article's favoriting users are unchanged

### Requirement: Favorites count and favorited flag in article output (RULE-003)
When rendering an article, the system SHALL report favoritesCount as the number of users who favorited it and favorited as true only when the current user has favorited it. The output MUST include the tag names as tagList and MUST omit id and user_id. With no current user, favorited MUST be false.

**Legacy**: RULE-003 — `app/models/article.rb:32-39` in `Article#as_json`

#### Scenario: Viewer has favorited the article
- **WHEN** an article favorited by three users, including the current user, is rendered
- **THEN** favoritesCount is 3 and favorited is true

#### Scenario: Viewer has not favorited the article
- **WHEN** an article favorited by two other users is rendered for a current user who has not favorited it
- **THEN** favoritesCount is 2 and favorited is false

#### Scenario: No current user
- **WHEN** an article is rendered with no current user
- **THEN** favorited is false and favoritesCount reflects the number of favoriting users

#### Scenario: Tag list and omitted identifiers
- **WHEN** an article with tags is rendered
- **THEN** tagList contains the tag names and the output contains neither id nor user_id
