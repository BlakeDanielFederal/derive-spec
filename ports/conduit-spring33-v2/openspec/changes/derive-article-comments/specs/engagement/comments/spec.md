# Spec Delta

## Purpose

Defines how users comment on articles: creating, validating, listing, deleting their own comments, and how a comment is presented. Clients of the article comment endpoints and the users who discuss articles rely on it.

## ADDED Requirements

### Requirement: Comment creation attributed to current user (RULE-024)
The system SHALL create a comment on an existing article from a submitted body, attribute it to the current user, and respond with a created status (201). Only the body is accepted as input. If validation fails, the system MUST respond with 422 and the validation errors. If the article slug does not exist, the system MUST respond with a not-found result (404).

**Legacy**: RULE-024 — `app/controllers/comments_controller.rb:8-16` in `CommentsController.create`

#### Scenario: Successful creation
- **WHEN** an authenticated user posts a comment with a body to an existing article slug
- **THEN** the comment is created with that user as its author
- **AND** the response status is 201

#### Scenario: Validation failure on creation
- **WHEN** a user posts a comment that fails validation
- **THEN** the response status is 422 and includes the validation errors

#### Scenario: Unknown article
- **WHEN** a user posts a comment to an article slug that does not exist
- **THEN** the response is a not-found result (404)

### Requirement: Comment body required on create (RULE-015)
The system MUST reject the creation of a comment whose body is blank.

**Legacy**: RULE-015 — `app/models/comment.rb:2-2` in `Comment`

#### Scenario: Blank body on creation
- **WHEN** a new comment is submitted with a blank body
- **THEN** validation fails and the comment is not created

#### Scenario: Present body on creation
- **WHEN** a new comment is submitted with a non-blank body, a user and an article
- **THEN** validation passes

### Requirement: Comment belongs to user and article (RULE-031)
The system MUST require every comment to belong to both a user and an article, and validation SHALL fail when either is missing.

**Legacy**: RULE-031 — `app/models/comment.rb:4-5` in `Comment`

#### Scenario: Comment without a user
- **WHEN** a comment is saved without a user
- **THEN** validation fails

#### Scenario: Comment without an article
- **WHEN** a comment is saved without an article
- **THEN** validation fails

### Requirement: Comment listing returns all comments (RULE-046)
When comments are listed for an article slug, the system SHALL return all comments in the system.

**Legacy**: RULE-046 — `app/controllers/comments_controller.rb:4-6` in `CommentsController.index`

#### Scenario: Listing comments
- **WHEN** comments are listed for an article slug
- **THEN** the response contains all comments in the system

### Requirement: Comment deletion limited to own comments (RULE-023)
The system SHALL let a user delete a comment only by looking it up among that user's own comments. A comment belonging to another user MUST NOT be deleted, and is treated as not found.

**Legacy**: RULE-023 — `app/controllers/comments_controller.rb:18-20` in `CommentsController.destroy`

#### Scenario: Deleting own comment
- **WHEN** a user deletes a comment id that belongs to that user
- **THEN** the comment is destroyed

#### Scenario: Deleting another user's comment
- **WHEN** a user deletes a comment id that belongs to a different user
- **THEN** the comment is not deleted
- **AND** the response is a not-found result

### Requirement: Comment JSON with author following flag (RULE-003)
When a comment is serialized for a current user, the system SHALL include a `following` flag that is true when the comment author's followed users include the current user. The system MUST exclude `id` and `user_id` from the output.

**Legacy**: RULE-003 — `app/models/comment.rb:7-12` in `Comment#as_json`

#### Scenario: Following flag computed
- **WHEN** a comment is serialized for a current user
- **THEN** `following` is true if the comment author's followed users include the current user, and false otherwise

#### Scenario: Internal identifiers excluded
- **WHEN** a comment is serialized
- **THEN** the output contains neither `id` nor `user_id`
