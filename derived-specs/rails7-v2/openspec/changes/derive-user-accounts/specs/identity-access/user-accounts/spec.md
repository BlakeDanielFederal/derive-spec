# Spec Delta

## Purpose

Defines the user account lifecycle: registration, uniqueness of identities, reading and updating the current account, the public representation of a user, the exposed account operations, and account deletion. API clients and downstream systems rely on it.

## ADDED Requirements

### Requirement: Registration creates a user (RULE-027)
The system SHALL accept registration details (username, email, password, and optional image and bio). It MUST save a valid user and return it with status 201. If validation fails, it MUST respond with status 422 and the errors.

**Legacy**: RULE-027 — `app/controllers/users_controller.rb:8-16` in `UsersController.create`

#### Scenario: Valid registration
- **WHEN** a client posts registration details that pass validation
- **THEN** the user is saved and returned with status 201

#### Scenario: Invalid registration
- **WHEN** a client posts registration details that fail validation
- **THEN** the response is status 422 with the errors

### Requirement: Email and username are unique on create (RULE-016)
The system MUST fail validation when a new user is created with an email or username that already belongs to an existing user.

**Legacy**: RULE-016 — `app/models/user.rb:8-8` in `User`

#### Scenario: Duplicate email on registration
- **WHEN** a new user is created with an email that already exists
- **THEN** validation fails and the user is not created

#### Scenario: Duplicate username on registration
- **WHEN** a new user is created with a username that already exists
- **THEN** validation fails and the user is not created

### Requirement: Authenticated user can view their own account (RULE-026)
The system SHALL return the authenticated user's own account when they view it.

**Legacy**: RULE-026 — `app/controllers/users_controller.rb:4-24` in `UsersController.current/custom_update`

#### Scenario: View current account
- **WHEN** an authenticated user requests their account
- **THEN** the user is returned

### Requirement: Authenticated user can update only their own account (RULE-026)
The system SHALL let an authenticated user update their own username, email, password, image and bio. It MUST save an update that passes validation. A failed update MUST return status 422 with the errors. The update MUST apply only to the caller's own account.

**Legacy**: RULE-026 — `app/controllers/users_controller.rb:4-24` in `UsersController.current/custom_update`

#### Scenario: Successful self-update
- **WHEN** an authenticated user submits changes that pass validation
- **THEN** the changes are saved to their own account and the user is returned

#### Scenario: Failed self-update
- **WHEN** an authenticated user submits changes that fail validation
- **THEN** the response is status 422 with the errors

#### Scenario: No editing of other users
- **WHEN** an authenticated user submits an update
- **THEN** only that user's own account is changed

### Requirement: User representation exposes only public profile fields (RULE-050)
The system MUST include only email, username, bio and image when a user is serialized.

**Legacy**: RULE-050 — `app/models/user.rb:37-39` in `User#as_json`

#### Scenario: Serialized user
- **WHEN** a user is serialized
- **THEN** the output contains only email, username, bio and image

### Requirement: Registration and profile lookup are the only public user operations (RULE-054)
The system SHALL route POST /api/users to registration and GET /api/users/:id to user lookup. Other actions on the users resource MUST NOT be routed.

**Legacy**: RULE-054 — `config/routes.rb:7-7` in `scope :api`

#### Scenario: Registration route
- **WHEN** a client sends POST /api/users
- **THEN** the registration action runs

#### Scenario: Lookup route
- **WHEN** a client sends GET /api/users/:id
- **THEN** the user show action runs

#### Scenario: Other actions not routed
- **WHEN** a client sends another action, such as DELETE /api/users/:id
- **THEN** the request is not routed to a users action

### Requirement: Current user is read and updated through /api/user (RULE-055)
The system SHALL route GET /api/user to the current-user read and PUT /api/user to the current-user update. PATCH MUST NOT be routed for update.

**Legacy**: RULE-055 — `config/routes.rb:8-9` in `scope :api`

#### Scenario: Read route
- **WHEN** an authenticated client sends GET /api/user
- **THEN** the current-user read action runs

#### Scenario: Update route
- **WHEN** an authenticated client sends PUT /api/user
- **THEN** the current-user update action runs

#### Scenario: PATCH not routed
- **WHEN** a client sends PATCH /api/user
- **THEN** the request is not routed to the update action

### Requirement: Deleting a user deletes their articles and comments (RULE-020)
The system MUST destroy a user's articles and comments when the user is destroyed.

**Legacy**: RULE-020 — `app/models/user.rb:22-23` in `User`

#### Scenario: User destroyed
- **WHEN** a user is destroyed
- **THEN** their articles and comments are destroyed too

### Requirement: Deletion is constrained by foreign keys and has no soft delete (RULE-039)
The database SHALL block deletion of a user or article while dependent articles or comments exist, unless they are removed first. Join rows in articles_tags, articles_users and followers MUST NOT be constrained by the database, so they remain after deletion. Accounts and articles have no status or deleted_at field.

**Legacy**: RULE-039 — `db/schema.rb:74-76` in `module level`

#### Scenario: Deletion with dependents
- **WHEN** deletion of a user or article is attempted while dependent articles or comments exist and they are not removed
- **THEN** the foreign keys block the deletion

#### Scenario: Join rows after deletion
- **WHEN** a user or article is deleted
- **THEN** rows in articles_tags, articles_users and followers are not removed by database constraints
