# Spec Delta

## Purpose

Defines the public tag taxonomy: who may read the list of tag names, and what integrity guarantees the article-tag association does and does not provide. Clients that display or filter by tags rely on it.

## ADDED Requirements

### Requirement: Tag list is publicly readable (RULE-042)
The system MUST return the names of all tags to any requester who asks for the tag list. The system SHALL NOT require authentication or authorization for this request.

**Legacy**: RULE-042 — `app/controllers/tags_controller.rb:2-6` in `TagsController`

#### Scenario: Unauthenticated request for the tag list
- **WHEN** a requester with no credentials asks for the list of tags
- **THEN** the system returns the names of all tags

#### Scenario: Authenticated request for the tag list
- **WHEN** a requester with valid credentials asks for the list of tags
- **THEN** the system returns the names of all tags

### Requirement: Article-tag association has no effective uniqueness or lookup index (RULE-046)
The system SHALL store the association between articles and tags without an effective index or constraint on article or tag. Duplicate article-tag pairs are therefore not prevented.

**Legacy**: RULE-046 — `db/schema.rb:26-30` in `create_table articles_tags`

#### Scenario: Duplicate article-tag pair is inserted
- **WHEN** an association row is inserted for an article and tag pair that already exists
- **THEN** the system accepts the row and does not reject it as a duplicate

#### Scenario: Association is looked up by article or tag
- **WHEN** association rows are queried by article or by tag
- **THEN** no effective index or constraint on article or tag applies to the lookup
