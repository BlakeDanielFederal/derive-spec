# Spec Delta

## Purpose

Defines how users create, list, delete and view comments on articles. Clients of the commenting endpoints rely on it for authorship, response outcomes and the comment representation.

## ADDED Requirements

### Requirement: Comment creation outcome (RULE-007)
When a user submits a comment on an article, the system SHALL save it and return the comment with a created status (201) and a location. If the comment cannot be saved, the system MUST return the validation errors with an unprocessable status (422). Only the comment body SHALL be accepted from the request.

**Legacy**: RULE-007 — `app/controllers/comments_controller.rb:11-15` in `CommentsController.create`

#### Scenario: Comment saved successfully
- **WHEN** a request to comment on an article is made and the comment is saved
- **THEN** the response has status 201, includes a location, and contains the comment JSON

#### Scenario: Comment fails to save
- **WHEN** a request to comment on an article is made and the comment cannot be saved
- **THEN** the response has status 422 and contains the validation errors

#### Scenario: Only body is accepted
- **WHEN** a create request includes fields other than the body
- **THEN** only the body is used to build the comment

### Requirement: Article must exist for comment actions (RULE-008)
Every comment action addressed to an article by slug SHALL require that an article with that slug exists. If no article has that slug, the action MUST NOT proceed and the request SHALL end in a not-found outcome.

**Legacy**: RULE-008 — `app/controllers/comments_controller.rb:24-26` in `CommentsController.set_article!`

#### Scenario: Unknown article slug
- **WHEN** a comment request is made with an article slug that matches no article
- **THEN** the request is rejected with a not-found outcome and no comment action is performed

#### Scenario: Known article slug
- **WHEN** a comment request is made with the slug of an existing article
- **THEN** the comment action proceeds

### Requirement: Only the author can delete a comment (RULE-028)
When a logged-in user requests deletion of a comment id that belongs to the user's own comments, the system SHALL permanently delete that comment. No status or soft-delete flag SHALL be kept, and no response body SHALL be rendered. The article slug in the URL SHALL NOT constrain which of the user's comments is deleted.

**Legacy**: RULE-028 — `app/controllers/comments_controller.rb:19-19` in `CommentsController.destroy`

#### Scenario: Author deletes own comment
- **WHEN** a logged-in user requests deletion of a comment id that is among the user's own comments
- **THEN** the comment is permanently removed and no response body is returned

#### Scenario: Comment on a different article
- **WHEN** a logged-in user requests deletion of their own comment through the URL of a different existing article
- **THEN** the comment is permanently removed

### Requirement: Comment listing is unscoped (RULE-035)
When a comment listing is requested for an article, the system SHALL return all comments under the key `comments`, without filtering by article. Each listed comment SHALL be rendered without the per-comment author and following details.

**Legacy**: RULE-035 — `app/controllers/comments_controller.rb:4-6` in `CommentsController.index`

#### Scenario: List comments for an article
- **WHEN** a request to list comments for an existing article is made
- **THEN** the response contains all comments under the key `comments`, regardless of which article they belong to

#### Scenario: Listed comments lack author details
- **WHEN** comments are returned by the listing
- **THEN** each comment has no author or following details added

### Requirement: Comment authorship stamped from the current user (RULE-036)
When a comment is built, the system SHALL set its author to the current user and attach it to the article found by slug. An author identifier supplied by the client MUST be ignored.

**Legacy**: RULE-036 — `app/controllers/comments_controller.rb:9-9` in `CommentsController.create`

#### Scenario: Author set from current user
- **WHEN** a user creates a comment on an article
- **THEN** the comment is attached to that article and its author is the current user

#### Scenario: Client-supplied author ignored
- **WHEN** a create request includes a user id for another user
- **THEN** the comment's author is still the current user

### Requirement: Comment JSON hides ids and adds author and following flag (RULE-045)
When a comment is serialized with a current user, the output SHALL exclude the comment id and the author's user id. It SHALL include the comment's author and a following flag, which is true when the author's following list includes the current user. With no current user the flag SHALL be false.

**Legacy**: RULE-045 — `app/models/comment.rb:7-12` in `Comment.as_json`

#### Scenario: Serialized with a current user
- **WHEN** a comment is serialized with a current user
- **THEN** the output omits the id and user id and includes the author and a following flag

#### Scenario: Author's following list includes the current user
- **WHEN** a comment is serialized and the author's following list includes the current user
- **THEN** the following flag is true

#### Scenario: No current user
- **WHEN** a comment is serialized with no current user
- **THEN** the following flag is false
