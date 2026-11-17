# Spec Delta

## Purpose

Defines how readers find articles: the filtered and paged article listing, the personalized feed of followed users' articles, the tag listing, and slug-based article addressing with nested comments. API clients and the rebuilt system rely on this contract.

## ADDED Requirements

### Requirement: Feed of followed users' articles (RULE-044)
The system SHALL return to an authenticated user the articles written by the users related to them through the follow relationship, ordered by creation time, newest first. Offset and limit parameters MUST NOT be applied to the feed.

**Legacy**: RULE-044 — `app/controllers/articles_controller.rb:15-19` in `ArticlesController.feed`

#### Scenario: Authenticated user requests the feed
- **WHEN** an authenticated user requests the feed
- **THEN** the system returns articles whose author is in the user's follow relationship, newest first

#### Scenario: Paging parameters supplied to the feed
- **WHEN** an authenticated user requests the feed with offset and limit values
- **THEN** the system ignores the paging parameters and returns the full feed

### Requirement: Public article listing with filters and pagination (RULE-045)
The system SHALL list articles ordered by creation time, newest first, and return a response containing the articles and an articlesCount. Tag, author and favorited filters SHALL be applied only when a value is supplied. Offset and limit SHALL be applied only when both are present. There is no default limit.

**Legacy**: RULE-045 — `app/controllers/articles_controller.rb:4-13` in `ArticlesController#index`

#### Scenario: List without parameters
- **WHEN** a request to list articles has no filter or paging parameters
- **THEN** the system returns all articles newest first, with the articles and an articlesCount

#### Scenario: Both offset and limit supplied
- **WHEN** a request to list articles supplies both offset and limit
- **THEN** the system returns only the requested page of articles
- **AND** articlesCount is computed on the paged result

#### Scenario: Only one paging parameter supplied
- **WHEN** a request to list articles supplies only offset or only limit
- **THEN** the system ignores paging and returns all matching articles

#### Scenario: Filters supplied
- **WHEN** a request to list articles supplies a tag, author or favorited filter
- **THEN** the system returns only articles matching the supplied filters

### Requirement: Article filter matching (RULE-058)
The system SHALL apply the tag, author and favorited filters by joining the related data and matching the tag name or username exactly.

**Legacy**: RULE-058 — `app/models/article.rb:12-14` in `Article scopes`

#### Scenario: Filter by tag name
- **WHEN** the listing is filtered by a tag name
- **THEN** only articles having a tag whose name exactly equals the value are returned

#### Scenario: Filter by author username
- **WHEN** the listing is filtered by a username
- **THEN** only articles by the user whose username exactly equals the value are returned

#### Scenario: Partial value does not match
- **WHEN** the filter value is only a partial match of a tag name or username
- **THEN** the system does not return articles for that partial match

### Requirement: Slug-keyed articles with nested comments and feed (RULE-051)
Under the versioned API, the system SHALL address articles by slug. Comments nested under an article SHALL support only list, create and delete. The feed SHALL be a collection-level address that does not conflict with slug addressing.

**Legacy**: RULE-051 — `config/routes.rb:14-17` in `scope :api`

#### Scenario: Comment operations under an article slug
- **WHEN** a request is made to the comments address of an article slug to list, create or delete comments
- **THEN** the system runs the corresponding comment operation

#### Scenario: Comment update or single show
- **WHEN** a client attempts to update a comment or show a single comment under an article
- **THEN** the system does not provide that operation

#### Scenario: Feed address is not treated as a slug
- **WHEN** a client sends GET to the feed address under the versioned API
- **THEN** the system runs the feed rather than looking up an article with slug "feed"

### Requirement: Root-level resource routes for comments, tags and articles (RULE-052)
The system SHALL dispatch standard REST verbs and paths for comments, tags and articles at the root level, outside the versioned API, to the matching controller action, with no route-level restriction on actions. Articles at these paths are keyed by id.

**Legacy**: RULE-052 — `config/routes.rb:2-4`

#### Scenario: Standard REST request at a root-level path
- **WHEN** a request matches a standard REST verb and path such as /articles, /tags or /comments
- **THEN** the request is dispatched to the matching controller action

#### Scenario: Root-level article addressed by id
- **WHEN** a request addresses a single article at the root-level path
- **THEN** the article is identified by its id, not its slug

### Requirement: Tag listing (RULE-060)
The system SHALL let a client retrieve the list of tags with GET /api/tags. The list operation SHALL be the only tag operation exposed under the versioned API.

**Legacy**: RULE-060 — `config/routes.rb:25-25` in `scope :api`

#### Scenario: Client lists tags
- **WHEN** a client sends GET /api/tags
- **THEN** the system returns the tag list

#### Scenario: Other tag operations under the versioned API
- **WHEN** a client attempts to create, update or delete a tag under /api/tags
- **THEN** the system does not provide that operation
