# Spec Delta

## Purpose

Defines how API clients authenticate with email and password, how authentication tokens are issued and verified, and which endpoints require a bearer token. Every other capability relies on the public-versus-protected split defined here.

## ADDED Requirements

### Requirement: Login rejects unknown email or wrong password (RULE-006)
When a login request supplies an email and password and either the user is not found or password authentication fails, the system MUST respond with 401 and the body {error: 'Unauthorized'}. The response MUST be identical for an unknown email and for a wrong password.

**Legacy**: RULE-006 — `app/controllers/authentication_controller.rb:4-13` in `AuthenticationController.login`

#### Scenario: Unknown email
- **WHEN** a login request supplies an email that matches no user, together with a password
- **THEN** the system responds 401 with {error: 'Unauthorized'}

#### Scenario: Wrong password
- **WHEN** a login request supplies the email of an existing user and an incorrect password
- **THEN** the system responds 401 with {error: 'Unauthorized'}, identical to the unknown-email response

### Requirement: Token signature and expiry verification (RULE-007)
When a token is presented for authentication, the system MUST verify its signature with the secret key and MUST check its expiry claim. For a valid token the system SHALL return the token's claims, readable by either string or symbol keys.

**Legacy**: RULE-007 — `app/controllers/concerns/json_web_token.rb:13-16` in `JsonWebToken.decode`

#### Scenario: Valid token
- **WHEN** a token with a valid signature and an unexpired expiry claim is presented
- **THEN** the system returns the token's claims, readable by string or symbol keys

#### Scenario: Tampered token
- **WHEN** a token whose signature does not verify against the secret key is presented
- **THEN** the system does not accept the token

#### Scenario: Expired token
- **WHEN** a token whose expiry time has passed is presented
- **THEN** the system does not accept the token

### Requirement: Bearer token required for API access (RULE-046)
For every request to a controller that does not skip authorization, the system MUST respond 401 with {errors: 'Unauthorized'} when the Authorization header token is missing or invalid, or when the user id in the token no longer exists. The token SHALL be the last space-separated segment of the Authorization header, and any scheme prefix is accepted.

**Legacy**: RULE-046 — `app/controllers/application_controller.rb:4-18` in `ApplicationController.authorize_request`

#### Scenario: Missing header
- **WHEN** a request to a protected endpoint carries no Authorization header
- **THEN** the system responds 401 with {errors: 'Unauthorized'}

#### Scenario: Invalid token
- **WHEN** a request to a protected endpoint carries an Authorization header whose token cannot be decoded
- **THEN** the system responds 401 with {errors: 'Unauthorized'}

#### Scenario: Deleted user
- **WHEN** a request carries a valid token whose user id no longer exists
- **THEN** the system responds 401 with {errors: 'Unauthorized'}

#### Scenario: Any scheme prefix
- **WHEN** a request carries a valid token as the last space-separated segment of the Authorization header, preceded by any scheme prefix
- **THEN** the system accepts the token and processes the request

### Requirement: Token expiry window (RULE-053)
When an authentication token is issued, the system MUST set its expiry claim to the expiry time as integer Unix epoch seconds and sign the payload into the token. The expiry SHALL default to 48 hours from issue, and a caller-supplied expiry MUST override the default.

**Legacy**: RULE-053 — `app/controllers/concerns/json_web_token.rb:8-11` in `JsonWebToken.encode`

#### Scenario: Default expiry
- **WHEN** a token is issued without an explicit expiry
- **THEN** the token's expiry claim is 48 hours from the time of issue, as integer epoch seconds

#### Scenario: Explicit expiry
- **WHEN** a token is issued with a caller-supplied expiry
- **THEN** the token's expiry claim is that supplied time instead of the 48-hour default

### Requirement: Public endpoints exempt from authentication (RULE-054)
The system MUST process requests to login, tag listing, profile viewing and user registration without authentication when no token is supplied. Other endpoints, including article listing, article viewing and comment listing, MUST require a token.

**Legacy**: RULE-054 — `app/controllers/tags_controller.rb:2-2` in `TagsController`

#### Scenario: Tag listing without token
- **WHEN** a request to list tags carries no token
- **THEN** the system processes the request without authentication

#### Scenario: Login, profile viewing and registration without token
- **WHEN** a request to log in, view a profile or register a user carries no token
- **THEN** the system processes the request without authentication

#### Scenario: Article listing without token
- **WHEN** a request to list articles carries no token
- **THEN** the system responds 401 with {errors: 'Unauthorized'}
