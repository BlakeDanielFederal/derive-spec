# Spec Delta

## Purpose

Defines how API callers prove their identity: email and password login, time-limited signed session tokens, bearer-token enforcement on protected endpoints, and the API route surface that exposes these entry points. Every API client relies on this contract.

## ADDED Requirements

### Requirement: Session token lifetime and signing (RULE-001)
The system SHALL issue each session token with an expiry of 48 hours after the time of issuance, recorded as epoch seconds in the token payload, and SHALL sign the token with the application secret. Expired tokens MUST be rejected.

**Legacy**: RULE-001 — `app/controllers/concerns/json_web_token.rb:8-11` in `JsonWebToken.encode`

#### Scenario: Token issued at login
- **WHEN** a token is issued for a login
- **THEN** the token carries an expiry 48 hours after issuance and is signed with the application secret

#### Scenario: Expired token presented
- **WHEN** a token whose expiry has passed is presented
- **THEN** the token is rejected as invalid

### Requirement: Bearer token required on protected endpoints (RULE-004)
The system SHALL respond 401 with {errors:'Unauthorized'} to a request to any non-exempt endpoint when the Authorization header token is missing, undecodable, badly signed, expired, or names a user that no longer exists. Otherwise the system MUST treat the token's user as the current user. The token is the last space-separated word of the Authorization header.

**Legacy**: RULE-004 — `app/controllers/application_controller.rb:4-18` in `ApplicationController.authorize_request`

#### Scenario: Valid token
- **WHEN** a request to a protected endpoint carries a valid, unexpired token for an existing user
- **THEN** the request proceeds with that user as the current user

#### Scenario: Missing token
- **WHEN** a request to a protected endpoint has no usable Authorization header token
- **THEN** the system responds 401 with {errors:'Unauthorized'}

#### Scenario: Malformed or badly signed token
- **WHEN** a request to a protected endpoint carries a token that cannot be decoded or has an invalid signature
- **THEN** the system responds 401 with {errors:'Unauthorized'}

#### Scenario: Expired token
- **WHEN** a request to a protected endpoint carries an expired token
- **THEN** the system responds 401 with {errors:'Unauthorized'}

#### Scenario: User no longer exists
- **WHEN** a request to a protected endpoint carries a valid token naming a user that has been deleted
- **THEN** the system responds 401 with {errors:'Unauthorized'}

### Requirement: Login with email and password (RULE-005)
The system SHALL, when given an email and password matching an existing user, respond 200 with the user's email, username, bio and image plus a session token. Otherwise it MUST respond 401 with {error:'Unauthorized'}, identically for an unknown email and a wrong password. Email matching MUST be exact and case-sensitive.

**Legacy**: RULE-005 — `app/controllers/authentication_controller.rb:4-13` in `AuthenticationController.login`

#### Scenario: Successful login
- **WHEN** a user with the given email exists and the password authenticates
- **THEN** the system responds 200 with the user's email, username, bio, image and a token

#### Scenario: Wrong password
- **WHEN** a user with the given email exists but the password does not authenticate
- **THEN** the system responds 401 with {error:'Unauthorized'}

#### Scenario: Unknown email
- **WHEN** no user has the given email
- **THEN** the system responds 401 with the same response as for a wrong password

#### Scenario: Email differing in case
- **WHEN** the supplied email differs from the stored email only in letter case
- **THEN** the system responds 401 with {error:'Unauthorized'}

### Requirement: API route surface (RULE-041)
The system SHALL dispatch a request under /api whose path matches a defined route to the corresponding controller action. Users MUST be exposed only for show and create, comments only for index, create and destroy, and tags only for index. No update or destroy route for users and no edit route for comments SHALL exist.

**Legacy**: RULE-041 — `config/routes.rb:5-26` in `Rails.application.routes.draw`

#### Scenario: Matching route
- **WHEN** a client calls a path under /api that matches a defined route
- **THEN** the request is dispatched to the listed controller action

#### Scenario: User update not routable
- **WHEN** a client attempts to update or delete a user under /api
- **THEN** no route matches and the request is not dispatched to a user action

#### Scenario: Comment edit not routable
- **WHEN** a client attempts to edit a comment under /api
- **THEN** no route matches and the request is not dispatched to a comment action
