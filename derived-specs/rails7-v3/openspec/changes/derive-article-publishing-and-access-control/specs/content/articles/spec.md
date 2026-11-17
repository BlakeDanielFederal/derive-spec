# Spec Delta

## Purpose

Defines the article management lifecycle: listing with filters, slug-based lookup, owner-only update and delete, the ownership check, article data constraints, and route exposure. Clients and the rebuilt system rely on it as the baseline contract for article behavior.

## ADDED Requirements

### Requirement: Article listing is newest first with filters (RULE-033)
The system SHALL return articles ordered by creation time, newest first. It SHALL filter by tag, author and favorited when those parameters are present. It SHALL apply offset and limit only when both are supplied; if only one is supplied, it SHALL be ignored.

**Legacy**: RULE-033 — `app/controllers/articles_controller.rb:4-13` in `ArticlesController#index`

#### Scenario: Default ordering
- **WHEN** a client requests the article list with no parameters
- **THEN** articles are returned ordered by creation time descending

#### Scenario: Filter by tag, author or favorited
- **WHEN** a client requests the list with a tag, author or favorited parameter
- **THEN** only articles matching the supplied filter are returned

#### Scenario: Both offset and limit supplied
- **WHEN** a client requests the list with both offset and limit
- **THEN** the result is paged according to those values

#### Scenario: Only one of offset or limit supplied
- **WHEN** a client requests the list with only offset or only limit
- **THEN** the parameter is ignored and no paging is applied

### Requirement: Article lookup by slug (RULE-034)
The system SHALL identify an article for slug-addressed actions by its slug, and SHALL use the first article with that slug.

**Legacy**: RULE-034 — `app/controllers/articles_controller.rb:71-73` in `ArticlesController#set_article!`

#### Scenario: Slug matches an article
- **WHEN** a slug-addressed action is requested with a slug that matches an article
- **THEN** the first article with that slug is used for the action

#### Scenario: Several articles share a slug
- **WHEN** more than one article has the requested slug
- **THEN** the first matching article is used

### Requirement: Ownership check (RULE-030)
The system SHALL treat a user as the owner of a resource only when the resource's recorded user identifier equals the current user's identifier.

**Legacy**: RULE-030 — `app/controllers/application_controller.rb:20-22` in `ApplicationController.owner?`

#### Scenario: Matching user
- **WHEN** the resource's user identifier equals the current user's identifier
- **THEN** the ownership check is true

#### Scenario: Different user
- **WHEN** the resource's user identifier differs from the current user's identifier
- **THEN** the ownership check is false

### Requirement: Only the owner can update an article (RULE-032)
The system MUST refuse an article update with an unauthorized response when the authenticated user is not the article's owner.

**Legacy**: RULE-032 — `app/controllers/articles_controller.rb:37-47` in `ArticlesController#update`

#### Scenario: Non-owner updates
- **WHEN** an authenticated user who does not own the article updates it
- **THEN** the system responds as unauthorized and the article is not changed

#### Scenario: Owner updates
- **WHEN** the authenticated owner updates the article
- **THEN** the update is applied

### Requirement: Only the owner can delete an article (RULE-027)
The system MUST refuse an article deletion with an unauthorized response when the authenticated user is not the article's owner.

**Legacy**: RULE-027 — `app/controllers/articles_controller.rb:49-55` in `ArticlesController#destroy`

#### Scenario: Non-owner deletes
- **WHEN** an authenticated user who does not own the article deletes it
- **THEN** the system responds as unauthorized and the article is not deleted

#### Scenario: Owner deletes
- **WHEN** the authenticated owner deletes the article
- **THEN** the article is deleted and its tag and favorite join records are removed

### Requirement: Article fields are not required at the storage level (RULE-011)
The database SHALL accept an article whose title, slug or body is missing, and SHALL accept articles with duplicate slugs, because the slug index is non-unique.

**Legacy**: RULE-011 — `db/schema.rb:14-24` in `create_table articles`

#### Scenario: Missing title or slug
- **WHEN** an article is saved with a null title or slug
- **THEN** the database accepts it

#### Scenario: Duplicate slug
- **WHEN** an article is saved with a slug already used by another article
- **THEN** the database accepts it

### Requirement: Unrestricted top-level resource routes (RULE-040)
The system SHALL route the full set of create, read, update and delete actions at the top-level paths for articles, comments and tags, without restriction.

**Legacy**: RULE-040 — `config/routes.rb:2-4` in `Rails.application.routes.draw`

#### Scenario: Top-level article path
- **WHEN** a client calls a top-level /articles path
- **THEN** the matching create, read, update or delete action is routed to the articles controller

#### Scenario: Top-level comments and tags paths
- **WHEN** a client calls a top-level /comments or /tags path
- **THEN** the matching action, including update and delete, is routed to the corresponding controller
