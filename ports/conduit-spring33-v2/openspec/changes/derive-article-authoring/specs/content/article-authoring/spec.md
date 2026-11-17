# Spec Delta

## Purpose

Defines how articles are created, validated, identified by slug, tagged, updated and deleted, including the rule that only an article's author may change or remove it. Authors and client applications of the content platform rely on it.

## ADDED Requirements

### Requirement: Slug derived from title (RULE-001)
The system SHALL derive an article's slug from its title each time the article is saved, on create and on update. The slug is the title in lowercase with runs of non-alphanumeric characters replaced by hyphens.

**Legacy**: RULE-001 — `app/models/article.rb:43-45` in `Article#generate_slug`

#### Scenario: Slug on create
- **WHEN** an article titled "How to Train Your Dragon" is created
- **THEN** the article's slug is "how-to-train-your-dragon"

#### Scenario: Slug on update
- **WHEN** an existing article is saved with a changed title
- **THEN** the article's slug is recomputed from the new title

### Requirement: Article lookup by slug (RULE-057)
The system SHALL identify a single article by the slug supplied with the request. The article whose slug matches is the one operated on. If no article matches, no article is found.

**Legacy**: RULE-057 — `app/controllers/articles_controller.rb:71-73` in `ArticlesController.set_article!`

#### Scenario: Existing slug
- **WHEN** a single-article action is requested with the slug of an existing article
- **THEN** that article is the one the action operates on

#### Scenario: Unmatched slug
- **WHEN** a single-article action is requested with a slug that matches no article
- **THEN** no article is found for the action

### Requirement: Slug is not required to be unique in storage (RULE-056)
The system's article storage MUST NOT reject an article solely because its slug equals the slug of another stored article. The slug is indexed for lookup only.

**Legacy**: RULE-056 — `db/migrate/20230104113934_create_articles.rb:13-13` in `CreateArticles.change`

#### Scenario: Two articles with the same slug
- **WHEN** two articles with the same slug are saved
- **THEN** storage accepts both

### Requirement: Article required fields (RULE-013)
The system MUST reject saving an article whose title, description or body is blank. The record MUST NOT be saved, and the errors MUST identify the blank field.

**Legacy**: RULE-013 — `app/models/article.rb:4-4` in `Article`

#### Scenario: Blank title
- **WHEN** an article is saved with a blank title
- **THEN** validation fails and the article is not saved
- **THEN** the errors identify the title

#### Scenario: Blank description or body
- **WHEN** an article is saved with a blank description or a blank body
- **THEN** validation fails and the article is not saved
- **THEN** the errors identify the blank field

### Requirement: Article title unique on creation (RULE-014)
The system MUST reject the creation of a new article whose title equals the title of another existing article. This check applies on creation only.

**Legacy**: RULE-014 — `app/models/article.rb:5-5` in `Article`

#### Scenario: Duplicate title on create
- **WHEN** a new article is created with a title identical to an existing article's title
- **THEN** validation fails and the article is not created

#### Scenario: Distinct title on create
- **WHEN** a new article is created with a title no other article has
- **THEN** the title uniqueness check passes

### Requirement: Create article with tags (RULE-021)
The system SHALL let an authenticated user create an article from a title, description, body and a list of tag names. The article MUST be owned by the current user. When the article saves, its tags are synced and the article is returned. When it fails validation, the system MUST respond with status 422 and the errors.

**Legacy**: RULE-021 — `app/controllers/articles_controller.rb:25-35` in `ArticlesController.create`

#### Scenario: Successful creation
- **WHEN** an authenticated user submits a valid title, description, body and tag list
- **THEN** the article is saved with the current user as its owner
- **THEN** its tags are synced and the article is returned

#### Scenario: Failed validation on creation
- **WHEN** an authenticated user submits an article that fails validation
- **THEN** the response status is 422 and includes the errors
- **THEN** no tags are synced

### Requirement: Tag sync by find-or-create (RULE-028)
When syncing a list of tag names to an article, the system SHALL find or create each tag by name and attach it to the article. A tag that does not yet exist MUST be created on demand.

**Legacy**: RULE-028 — `app/models/article.rb:16-22` in `Article#sync_tags`

#### Scenario: Existing tag
- **WHEN** tags are synced with a name that matches an existing tag
- **THEN** the existing tag is attached to the article

#### Scenario: New tag
- **WHEN** tags are synced with a name that matches no existing tag
- **THEN** a tag with that name is created and attached to the article

### Requirement: Ownership check (RULE-012)
The system SHALL treat a user as the owner of a record only if the record's user id equals the current user's id.

**Legacy**: RULE-012 — `app/controllers/application_controller.rb:20-22` in `ApplicationController.owner?`

#### Scenario: Matching user
- **WHEN** an ownership check is made for a record whose user id equals the current user's id
- **THEN** the user is the owner

#### Scenario: Different user
- **WHEN** an ownership check is made for a record whose user id differs from the current user's id
- **THEN** the user is not the owner

### Requirement: Only author may update article (RULE-004)
The system SHALL allow only an article's owner to update it. A non-owner MUST receive 401 Unauthorized. An owner's valid update is saved and the article is returned. An update that fails validation MUST yield status 422 with the errors.

**Legacy**: RULE-004 — `app/controllers/articles_controller.rb:37-47` in `ArticlesController.update`

#### Scenario: Non-owner update
- **WHEN** a user who does not own an article attempts to update it
- **THEN** the response status is 401 Unauthorized
- **THEN** the article is unchanged

#### Scenario: Owner valid update
- **WHEN** the owner updates the article with valid data
- **THEN** the update is saved and the article is returned

#### Scenario: Owner invalid update
- **WHEN** the owner updates the article with data that fails validation
- **THEN** the response status is 422 and includes the errors

### Requirement: Only author may delete article (RULE-019)
The system SHALL allow only an article's owner to delete it. A non-owner MUST receive 401. An owner's article is destroyed.

**Legacy**: RULE-019 — `app/controllers/articles_controller.rb:49-55` in `ArticlesController.destroy`

#### Scenario: Non-owner delete
- **WHEN** a user who does not own an article attempts to delete it
- **THEN** the response status is 401
- **THEN** the article still exists

#### Scenario: Owner delete
- **WHEN** the owner deletes the article
- **THEN** the article is destroyed
