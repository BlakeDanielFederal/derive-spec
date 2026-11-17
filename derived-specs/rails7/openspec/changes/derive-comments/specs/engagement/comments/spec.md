# Spec Delta

## Purpose

Defines how readers and authors comment on articles: creating, listing and deleting comments, and how a comment is represented to API consumers. Clients of the comments API rely on this contract.

## ADDED Requirements

### Requirement: Comment creation is attributed to the current user (RULE-027)
When a signed-in user submits a comment body for an article identified by its slug, the system SHALL create the comment attributed to the current user and respond with status 201 and the created comment. Only the body SHALL be accepted from the client; any client-supplied author is ignored.

**Legacy**: RULE-027 — `app/controllers/comments_controller.rb:8-16` in `CommentsController.create`

#### Scenario: Successful creation
- **WHEN** a signed-in user submits a body for an existing article slug and the comment is saved
- **THEN** the system responds with 201 and the created comment, attributed to the current user

#### Scenario: Client-supplied author ignored
- **WHEN** a signed-in user submits a body together with a different user id
- **THEN** the created comment is attributed to the current user, not the supplied user

### Requirement: Users delete only their own comments (RULE-024)
The system SHALL destroy a comment only when its id is among the current user's own comments. A comment id that is not among the user's own comments MUST be treated as not found, and the comment MUST remain.

**Legacy**: RULE-024 — `app/controllers/comments_controller.rb:18-20` in `CommentsController.destroy`

#### Scenario: Deleting own comment
- **WHEN** a user requests deletion of a comment id that belongs to them
- **THEN** the comment is destroyed

#### Scenario: Deleting another user's comment
- **WHEN** a user requests deletion of a comment id that belongs to another user
- **THEN** the request is treated as not found and the comment is not destroyed

### Requirement: Comment listing returns all comments (RULE-052)
When a comment list is requested for an article slug, the system SHALL return all comments from all articles, not only those of the requested article.

**Legacy**: RULE-052 — `app/controllers/comments_controller.rb:4-6` in `CommentsController.index`

#### Scenario: List requested for an article
- **WHEN** the comment list is requested for an article slug and comments exist on several articles
- **THEN** the response contains the comments from all articles

### Requirement: Comment representation with author and following flag (RULE-003)
A serialized comment SHALL omit its own id and the author's user id, SHALL include the author as a nested user, and SHALL include a following flag. The following flag is true when the comment author's following list includes the current user, and false when there is no current user.

**Legacy**: RULE-003 — `app/models/comment.rb:7-12` in `Comment#as_json`

#### Scenario: Representation fields
- **WHEN** a comment is serialized
- **THEN** the output omits id and user_id and includes author and following

#### Scenario: Following when the author's following list includes the viewer
- **WHEN** a comment is serialized for a current user who is in the comment author's following list
- **THEN** following is true

#### Scenario: No viewer
- **WHEN** a comment is serialized with no current user
- **THEN** following is false
