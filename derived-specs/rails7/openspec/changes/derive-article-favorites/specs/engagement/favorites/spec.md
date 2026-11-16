# Spec Delta

## Purpose

Lets authenticated users favorite and unfavorite articles identified by slug, so they can signal appreciation for an article and later withdraw it. Clients of the article API rely on these operations behaving consistently, including when requests are repeated.

## ADDED Requirements

### Requirement: Favorite or unfavorite an article by slug (RULE-026)
The system SHALL, when a favorite or unfavorite action is requested for an article identified by its slug, apply that action for the current user and article, and SHALL return the article.

**Legacy**: RULE-026 — `app/controllers/articles_controller.rb:57-67` in `ArticlesController.favorite/unfavorite`

#### Scenario: Favorite an article by slug
- **WHEN** the current user requests to favorite the article identified by a given slug
- **THEN** the favorite action is applied for that user and that article
- **AND** the article is returned

#### Scenario: Unfavorite an article by slug
- **WHEN** the current user requests to unfavorite the article identified by a given slug
- **THEN** the unfavorite action is applied for that user and that article
- **AND** the article is returned

### Requirement: Favoriting is idempotent (RULE-031)
The system MUST add the user to the article's favoriting users only if the user is not already included, so that a repeated favorite does not create a duplicate.

**Legacy**: RULE-031 — `app/models/article.rb:24-26` in `Article#favorite`

#### Scenario: First favorite
- **WHEN** a user who has not favorited an article favorites it
- **THEN** the user is added to the article's favoriting users

#### Scenario: Duplicate favorite ignored
- **WHEN** a user who has already favorited an article favorites it again
- **THEN** the user remains in the article's favoriting users exactly once
- **AND** no duplicate favorite is created

### Requirement: Unfavorite removes the user from favoriting users (RULE-032)
The system SHALL remove the user from the article's favoriting users when the user unfavorites the article. Removing a user who is not in the list MUST have no effect.

**Legacy**: RULE-032 — `app/models/article.rb:28-30` in `Article#unfavorite`

#### Scenario: Unfavorite an existing favorite
- **WHEN** a user who has favorited an article unfavorites it
- **THEN** the user is removed from the article's favoriting users

#### Scenario: Unfavorite without a prior favorite
- **WHEN** a user who has not favorited an article unfavorites it
- **THEN** the article's favoriting users are unchanged

### Requirement: Favorite and unfavorite operations on the article favorite endpoint (RULE-036)
The system SHALL expose favoriting as a POST and unfavoriting as a DELETE on the article-scoped favorite endpoint `/api/articles/:slug/favorite`. These operations MUST take precedence over the general articles resource routes.

**Legacy**: RULE-036 — `config/routes.rb:11-12` in `Rails.application.routes.draw`

#### Scenario: POST creates a favorite
- **WHEN** a POST request is made to `/api/articles/:slug/favorite`
- **THEN** the favorite operation runs and the favorite is created

#### Scenario: DELETE retires a favorite
- **WHEN** a DELETE request is made to `/api/articles/:slug/favorite`
- **THEN** the unfavorite operation runs and the favorite is retired
