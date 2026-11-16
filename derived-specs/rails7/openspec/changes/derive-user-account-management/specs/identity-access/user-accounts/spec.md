# Spec Delta

## Purpose

Defines the user account lifecycle for the platform: how people register, how authenticated users update their own account, what happens to a user's content when the account is deleted, and which account details are exposed to others. Client applications and downstream consumers of user data rely on it.

## ADDED Requirements

### Requirement: User registration (RULE-008)
The system SHALL allow a person to register by supplying username, email and password, and optionally image and bio. When validation of the supplied values fails, the system MUST reject the registration with a 422 response that carries the validation errors.

**Legacy**: RULE-008 — `app/controllers/users_controller.rb:8-16` in `UsersController.create`

#### Scenario: Registration fails validation
- **WHEN** a person submits registration parameters that fail model validation
- **THEN** the system responds with 422 and the validation errors

#### Scenario: Registration with permitted parameters
- **WHEN** a person submits a username, email and password that pass validation, optionally with image and bio
- **THEN** the account is created with those values

### Requirement: Update own account (RULE-029)
The system SHALL allow an authenticated user to update their own account. When validation of the updated values fails, the system MUST reject the update with a 422 response that carries the errors.

**Legacy**: RULE-029 — `app/controllers/users_controller.rb:18-24` in `UsersController.custom_update`

#### Scenario: Update fails validation
- **WHEN** an authenticated user submits account changes that fail validation
- **THEN** the system responds with 422 and the errors

#### Scenario: Update succeeds
- **WHEN** an authenticated user submits account changes that pass validation
- **THEN** the user's own account is updated with those changes

### Requirement: Deleting a user deletes their articles and comments (RULE-033)
When a user is deleted, the system SHALL also delete the articles and comments that belong to that user.

**Legacy**: RULE-033 — `app/models/user.rb:22-23` in `User`

#### Scenario: User with content is deleted
- **WHEN** a user who has articles and comments is deleted
- **THEN** that user's articles and comments are destroyed

### Requirement: User public representation limited to safe fields (RULE-056)
Whenever a user is serialized for output, the system MUST include only the email, username, bio and image fields and MUST NOT include any other account attribute.

**Legacy**: RULE-056 — `app/models/user.rb:37-39` in `User#as_json`

#### Scenario: User is serialized
- **WHEN** a user is serialized for output
- **THEN** the output contains only email, username, bio and image
