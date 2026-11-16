# Spec Delta

## Purpose

Defines how articles are created, edited, deleted and looked up by slug, and how ownership limits who may change or remove an article. Clients and authors of articles rely on it.

## ADDED Requirements

### Requirement: Slug derived from title on every save (RULE-001)
The system SHALL set an article's slug from its title each time the article is saved, on create and on update. The slug MUST be lowercase, URL-safe and hyphen-separated.

**Legacy**: RULE-001 — `app/models/article.rb:43-45` in `Article#generate_slug`

#### Scenario: Slug set on create
- **WHEN** an article titled "Hello World Again" is created
- **THEN** its slug is "hello-world-again"

#### Scenario: Slug recomputed on update
- **WHEN** an existing article is saved after its title changes to "New Title"
- **THEN** its slug is "new-title"

### Requirement: Article creation with tag sync (RULE-025)
The system SHALL create an article from the supplied title, description, body and tag list. When the save succeeds, it MUST synchronize the article's tags and return the saved article.

**Legacy**: RULE-025 — `app/controllers/articles_controller.rb:25-35` in `ArticlesController.create`

#### Scenario: Successful creation
- **WHEN** a user submits an article with title, description, body and tag list, and the save succeeds
- **THEN** the tags are synchronized and the saved article is returned

#### Scenario: Missing article payload
- **WHEN** a creation request does not include the article key
- **THEN** the request is rejected as a missing parameter and no article is created

### Requirement: Tag sync by name with find-or-create (RULE-030)
When given a list of tag names, the system SHALL find or create a tag for each name and attach it to the article.

**Legacy**: RULE-030 — `app/models/article.rb:16-22` in `Article#sync_tags`

#### Scenario: Existing tag attached
- **WHEN** a tag name in the list matches an existing tag
- **THEN** that tag is attached to the article

#### Scenario: New tag created
- **WHEN** a tag name in the list matches no existing tag
- **THEN** a tag with that name is created and attached to the article

### Requirement: Article lookup by slug (RULE-013)
The system SHALL locate the article for edit and delete requests by its slug. When no article matches the slug, the request MUST fail without returning an article.

**Legacy**: RULE-013 — `app/controllers/articles_controller.rb:71-73` in `ArticlesController.set_article!`

#### Scenario: Slug matches an article
- **WHEN** a request identifies an article by a slug that matches an article
- **THEN** that article is used for the request

#### Scenario: No article matches
- **WHEN** a request identifies an article by a slug that matches no article
- **THEN** the request fails and no article is returned

### Requirement: Slug is not required to be unique (RULE-067)
The system SHALL accept saving two articles that have the same slug. The title, slug, description and body of an article MAY be empty at the storage level.

**Legacy**: RULE-067 — `db/migrate/20230104113934_create_articles.rb:13-13` in `CreateArticles.change`; also cited `db/schema.rb:22-22`

#### Scenario: Two articles share a slug
- **WHEN** two articles are saved with the same slug
- **THEN** both are stored

### Requirement: Only the author may edit an article (RULE-005)
The system SHALL reject an edit request with 401 Unauthorized when the current user is not the owner of the article found by slug.

**Legacy**: RULE-005 — `app/controllers/articles_controller.rb:37-47` in `ArticlesController.update`

#### Scenario: Non-owner edit rejected
- **WHEN** a user who is not the article's owner requests an edit
- **THEN** the system responds 401 Unauthorized and the article is unchanged

### Requirement: Only the author may delete an article (RULE-023)
When the current user is the owner of the article found by slug, the system SHALL permanently destroy the article on a delete request.

**Legacy**: RULE-023 — `app/controllers/articles_controller.rb:49-55` in `ArticlesController.destroy`

#### Scenario: Owner deletes
- **WHEN** the owner requests deletion of their article
- **THEN** the article is destroyed and no longer exists

### Requirement: Owner check (RULE-049)
The system SHALL treat a record as owned by the current user only if the record's user reference equals the current user's id.

**Legacy**: RULE-049 — `app/controllers/application_controller.rb:20-22` in `ApplicationController.owner?`

#### Scenario: Matching user
- **WHEN** a record's user reference equals the current user's id
- **THEN** the ownership check is true

#### Scenario: Different user
- **WHEN** a record's user reference differs from the current user's id
- **THEN** the ownership check is false

### Requirement: No state or status fields on articles (RULE-043)
The system MUST NOT provide published, draft or soft-delete states for articles. Deleting an article SHALL be a hard delete.

**Legacy**: RULE-043 — `db/schema.rb:13-77`

#### Scenario: Deletion is permanent
- **WHEN** an article is deleted
- **THEN** no record of it remains marked as deleted or draft

### Requirement: Record timestamps (RULE-044)
The system SHALL record created and updated times on every article when it is created or updated. Both values MUST be present.

**Legacy**: RULE-044 — `db/schema.rb:20-69` in `create_table articles / comments / tags / users`

#### Scenario: Timestamps on create
- **WHEN** an article is created
- **THEN** its created and updated times are set

#### Scenario: Updated time on update
- **WHEN** an article is updated
- **THEN** its updated time is present
