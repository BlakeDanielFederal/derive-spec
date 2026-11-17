# Spec Delta

## Purpose

Defines how authenticated users favorite and unfavorite articles, how favorite state is kept per user, and how an article is represented with its favorite data. Clients and downstream systems rely on it to show and change engagement with articles.

## ADDED Requirements

### Requirement: Favorite and unfavorite return the article from the acting user's viewpoint (RULE-022)
When a user favorites or unfavorites an article, the system SHALL record or remove the favorite and then return the article as seen by that acting user.

**Legacy**: RULE-022 — `app/controllers/articles_controller.rb:57-67` in `ArticlesController.favorite/unfavorite`

#### Scenario: Favorite returns article for acting user
- **WHEN** an authenticated user favorites an article they have not favorited
- **THEN** the favorite is recorded
- **AND** the returned article shows favorited as true for that user

#### Scenario: Unfavorite returns article for acting user
- **WHEN** an authenticated user unfavorites an article they have favorited
- **THEN** the favorite is removed
- **AND** the returned article shows favorited as false for that user

### Requirement: Favoriting is idempotent (RULE-029)
The system SHALL add the user to the article's favoriting users only if the user is not already among them, so favoriting an already-favorited article leaves it unchanged.

**Legacy**: RULE-029 — `app/models/article.rb:24-26` in `Article#favorite`

#### Scenario: First favorite
- **WHEN** a user favorites an article they have not favorited
- **THEN** the user is added to the article's favoriting users
- **AND** the favorites count increases by one

#### Scenario: Repeat favorite
- **WHEN** a user favorites an article they have already favorited
- **THEN** nothing changes
- **AND** the favorites count stays the same

### Requirement: Unfavoriting removes the user's favorite (RULE-030)
The system SHALL remove the user from the article's favoriting users when the user unfavorites it, and unfavoriting an article the user has not favorited MUST do nothing.

**Legacy**: RULE-030 — `app/models/article.rb:28-30` in `Article#unfavorite`

#### Scenario: Unfavorite a favorited article
- **WHEN** a user who has favorited an article unfavorites it
- **THEN** the user is no longer among the article's favoriting users
- **AND** the favorites count decreases by one

#### Scenario: Unfavorite a non-favorited article
- **WHEN** a user who has not favorited an article unfavorites it
- **THEN** nothing changes

### Requirement: Favorite endpoint accepts favorite and unfavorite by slug (RULE-034)
The system SHALL expose the article favorite endpoint at `/api/articles/:slug/favorite`, where POST creates the favorite and DELETE retires it for the article identified by the slug.

**Legacy**: RULE-034 — `config/routes.rb:11-12` in `scope :api`

#### Scenario: POST creates favorite
- **WHEN** a POST request is made to `/api/articles/:slug/favorite` for an existing article
- **THEN** the article is favorited by the requesting user

#### Scenario: DELETE retires favorite
- **WHEN** a DELETE request is made to `/api/articles/:slug/favorite` for an existing article
- **THEN** the requesting user's favorite of the article is removed

### Requirement: Article JSON representation includes favorite data (RULE-002)
The system SHALL serialize an article with `favorited` (true only if the current user has favorited it, false when there is no current user), `favoritesCount` (the number of users who favorited it) and `tagList` (the tag names), and MUST exclude the article's `id` and `user_id`.

**Legacy**: RULE-002 — `app/models/article.rb:32-39` in `Article#as_json`

#### Scenario: Current user has favorited
- **WHEN** an article favorited by the current user is serialized for that user
- **THEN** `favorited` is true
- **AND** `favoritesCount` equals the total number of users who favorited it
- **AND** `tagList` lists the article's tag names

#### Scenario: No current user
- **WHEN** an article is serialized with no current user
- **THEN** `favorited` is false

#### Scenario: Internal identifiers excluded
- **WHEN** an article is serialized
- **THEN** the output contains neither `id` nor `user_id`
