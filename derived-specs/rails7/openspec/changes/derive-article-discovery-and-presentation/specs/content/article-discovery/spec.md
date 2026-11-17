# Spec Delta

## Purpose

Lets readers find and view articles. It covers the article listing with filters and paging, the personal feed of followed users' articles, the tag listing, and the article representation with author, favorite state and tags. Read-only API clients rely on it.

## ADDED Requirements

### Requirement: Article listing newest first with optional paging (RULE-051)
The system SHALL return articles ordered by creation time, newest first. When both offset and limit are supplied, the system MUST apply them to the result. Otherwise the system MUST return all articles without paging, and it SHALL NOT apply a default or maximum page size. The response SHALL include an article count (articlesCount) taken from the paged result.

**Legacy**: RULE-051 — `app/controllers/articles_controller.rb:4-13` in `ArticlesController.index`

#### Scenario: Listing without paging parameters
- **WHEN** a client requests the article listing without offset and limit
- **THEN** all articles are returned, ordered newest first

#### Scenario: Listing with offset and limit
- **WHEN** a client requests the article listing with both offset and limit
- **THEN** the offset and limit are applied to the newest-first result
- **AND** articlesCount reflects the articles in the returned page

#### Scenario: Only one paging parameter supplied
- **WHEN** a client requests the article listing with only offset or only limit
- **THEN** no paging is applied and all articles are returned

### Requirement: Article filters by tag, author and favoriter (RULE-055, RULE-051)
The system SHALL let the article listing be narrowed by tag name, author username or favoriter username. Each filter MUST return only articles with an exact match on the supplied value: the tag name, the author's username, or the username of a user who favorited the article.

**Legacy**: RULE-055 — `app/models/article.rb:12-14` in `Article (scopes)`

**Legacy**: RULE-051 — `app/controllers/articles_controller.rb:4-13` in `ArticlesController.index`

#### Scenario: Filter by tag
- **WHEN** a client lists articles with a tag filter value
- **THEN** only articles that have a tag whose name exactly matches the value are returned

#### Scenario: Filter by author
- **WHEN** a client lists articles with an author filter value
- **THEN** only articles whose author's username exactly matches the value are returned

#### Scenario: Filter by favoriter
- **WHEN** a client lists articles with a favoriter filter value
- **THEN** only articles favorited by a user whose username exactly matches the value are returned

#### Scenario: No match
- **WHEN** a client supplies a filter value that matches no tag or username exactly
- **THEN** no articles are returned

### Requirement: Feed of followed users' articles (RULE-050)
The system SHALL provide an authenticated user with a feed of the articles whose author is among the users in that user's followers collection. The feed MUST NOT be paged.

**Legacy**: RULE-050 — `app/controllers/articles_controller.rb:15-19` in `ArticlesController.feed`

#### Scenario: Authenticated user requests feed
- **WHEN** an authenticated user requests the feed
- **THEN** all articles whose author is in the user's followers collection are returned, without paging

#### Scenario: Article by an unrelated author
- **WHEN** an authenticated user requests the feed
- **THEN** articles by authors who are not in the user's followers collection are not included

### Requirement: Article representation with favorites and tags (RULE-002)
The system SHALL represent an article without its id and user_id. The representation MUST include the author (the article's user), a favorited flag, a favoritesCount equal to the number of users who favorited the article, and a tagList of the article's tag names. The favorited flag MUST be true when the viewing user has favorited the article, and false otherwise, including when there is no viewing user.

**Legacy**: RULE-002 — `app/models/article.rb:32-39` in `Article#as_json`

#### Scenario: Viewer has favorited the article
- **WHEN** an article is serialized for a signed-in viewing user who has favorited it
- **THEN** favorited is true
- **AND** favoritesCount equals the number of users who favorited the article

#### Scenario: Viewer has not favorited the article
- **WHEN** an article is serialized for a signed-in viewing user who has not favorited it
- **THEN** favorited is false

#### Scenario: No viewing user
- **WHEN** an article is serialized with no signed-in viewing user
- **THEN** favorited is false

#### Scenario: Internal identifiers omitted
- **WHEN** an article is serialized
- **THEN** the output contains no id or user_id field
- **AND** it contains the author and tagList with the article's tag names

### Requirement: Tag listing (RULE-069)
The system SHALL return, for any request, an array of the names of all tags.

**Legacy**: RULE-069 — `app/controllers/tags_controller.rb:4-6` in `TagsController.index`

#### Scenario: Tags requested
- **WHEN** a client requests the tag listing
- **THEN** an array containing the name of every tag is returned

#### Scenario: Unauthenticated request
- **WHEN** a client with no signed-in user requests the tag listing
- **THEN** the array of all tag names is returned
