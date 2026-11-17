# Spec Delta

## Purpose

Defines the user account lifecycle: sign-up, viewing the current user, updating one's own profile, the public representation of a user, and what happens to a user's content when the account is destroyed. API clients and downstream systems rely on it.

## ADDED Requirements

### Requirement: Unauthenticated sign-up (RULE-038)
The system SHALL allow an unauthenticated visitor to register by submitting a user payload with username, email, password and optionally image and bio. On success the system MUST create the user and respond with status 201, the user as JSON under a root key exposing public fields only, and a location for the new user. On validation failure the system MUST respond with status 422 and an errors payload. A request without a user payload MUST be rejected as a bad request.

**Legacy**: RULE-038 — `app/controllers/users_controller.rb:2-16` in `UsersController.create`

#### Scenario: Successful sign-up
- **WHEN** a visitor submits a valid user payload
- **THEN** the system creates the user and responds 201 with the user as JSON (public fields only) and a location for the new user

#### Scenario: Validation failure
- **WHEN** a visitor submits a user payload that fails validation
- **THEN** the system responds 422 with an errors payload

#### Scenario: Missing user payload
- **WHEN** a visitor submits a request with no user payload
- **THEN** the system rejects the request as a bad request

### Requirement: Current user view (RULE-043)
The system SHALL return the email, username, bio and image of the authenticated user when the current-user endpoint is called with a valid token.

**Legacy**: RULE-043 — `app/controllers/users_controller.rb:4-6` in `UsersController#current`

#### Scenario: Valid token
- **WHEN** the current-user endpoint is called with a valid token
- **THEN** the system returns the caller's email, username, bio and image

### Requirement: Update own profile (RULE-016)
The system SHALL allow an authenticated user to update only their own account, without supplying a user identifier. When validation passes the system MUST respond with status 200 and the updated user. When validation fails the system MUST respond with status 422 and the errors.

**Legacy**: RULE-016 — `app/controllers/users_controller.rb:18-24` in `UsersController#custom_update`

#### Scenario: Successful update
- **WHEN** an authenticated user submits a user payload that passes validation
- **THEN** the system responds 200 with the updated user

#### Scenario: Validation failure on update
- **WHEN** an authenticated user submits a user payload that fails validation
- **THEN** the system responds 422 with the errors

#### Scenario: Only the current user is updated
- **WHEN** an authenticated user submits an update
- **THEN** the update applies to that user's own account and no other

### Requirement: Public user serialization (RULE-039)
The system SHALL expose only email, username, bio and image whenever a user is output as JSON.

**Legacy**: RULE-039 — `app/models/user.rb:37-39` in `User#as_json`

#### Scenario: User serialized to JSON
- **WHEN** a user is serialized to JSON
- **THEN** the output contains only email, username, bio and image

### Requirement: Cascade deletion of user content (RULE-020)
The system SHALL destroy a user's articles and comments when the user is destroyed, and MUST remove the user's follower relationship rows with them.

**Legacy**: RULE-020 — `app/models/user.rb:22-23` in `User`

#### Scenario: User destroyed
- **WHEN** a user is destroyed
- **THEN** the user's articles and comments are destroyed

#### Scenario: Follower relationships removed
- **WHEN** a user is destroyed
- **THEN** the follower join rows involving the user are removed
