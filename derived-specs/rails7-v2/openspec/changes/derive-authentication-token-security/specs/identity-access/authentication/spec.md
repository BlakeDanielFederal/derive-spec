# Spec Delta

## Purpose

Defines how clients sign in with credentials, how signed access tokens are issued and verified, and how protected endpoints enforce bearer-token authentication. Every client of the API and every protected endpoint relies on it.

## ADDED Requirements

### Requirement: Login with email and password (RULE-005)
The system SHALL accept an email and password at login. If the user exists and the password authenticates, the system MUST return 200 with a signed token for the user's id and the user's data. Otherwise it MUST return 401 with body {error:'Unauthorized'}. An unknown email and a wrong password MUST produce the same response.

**Legacy**: RULE-005 — `app/controllers/authentication_controller.rb:4-13` in `AuthenticationController.login`

#### Scenario: Valid credentials
- **WHEN** a client submits the email and password of an existing user and the password authenticates
- **THEN** the system responds 200 with a token for that user's id and the user's JSON

#### Scenario: Wrong password
- **WHEN** a client submits an existing user's email with an incorrect password
- **THEN** the system responds 401 with {error:'Unauthorized'}

#### Scenario: Unknown email
- **WHEN** a client submits an email that matches no user
- **THEN** the system responds 401 with {error:'Unauthorized'}, identical to the wrong-password response

### Requirement: Login endpoint (RULE-053)
The system SHALL expose login at POST /api/auth/login and MUST handle such requests with the credential login behavior.

**Legacy**: RULE-053 — `config/routes.rb:6-6` in `scope :api`

#### Scenario: Login request routed
- **WHEN** a client sends POST /api/auth/login with credentials
- **THEN** the request is handled by the login behavior

### Requirement: Token verification on decode (RULE-006)
The system SHALL verify a presented token's signature against the application secret and check its expiry claim. If verification passes, the system MUST make the token's claims available to the caller, readable by string or symbol key.

**Legacy**: RULE-006 — `app/controllers/concerns/json_web_token.rb:13-16` in `JsonWebToken.decode`

#### Scenario: Valid token
- **WHEN** a token with a valid signature and a non-expired exp claim is presented
- **THEN** its claims are returned and can be read by string or symbol key

#### Scenario: Invalid signature
- **WHEN** a token whose signature does not match the application secret is presented
- **THEN** the token is not accepted and its claims are not returned

### Requirement: Token signing with the application secret (RULE-047)
The system SHALL sign issued tokens with the application's secret key base, using the signing algorithm default of the token library.

**Legacy**: RULE-047 — `app/controllers/concerns/json_web_token.rb:6-10` in `JsonWebToken.encode`

#### Scenario: Token signed with secret
- **WHEN** a token is issued for a payload
- **THEN** the token is signed with the application secret and verifies successfully against that same secret

### Requirement: Token lifetime of 48 hours (RULE-048)
The system SHALL set a token's expiry to 48 hours after issue, stored as integer epoch seconds in the exp claim, when no explicit expiry is supplied. A caller-supplied expiry MUST override the default, and any exp already in the payload MUST be overwritten.

**Legacy**: RULE-048 — `app/controllers/concerns/json_web_token.rb:8-9` in `JsonWebToken.encode`

#### Scenario: Default expiry
- **WHEN** a token is issued without an explicit expiry
- **THEN** its exp claim equals the time 48 hours from now in whole epoch seconds

#### Scenario: Explicit expiry
- **WHEN** a token is issued with a caller-supplied expiry
- **THEN** its exp claim reflects the supplied expiry instead of the 48-hour default

### Requirement: Bearer token required for protected endpoints (RULE-042)
The system SHALL require a valid token in the Authorization header for every endpoint not exempted from authorization. If the token decodes and its user exists, that user MUST become the current user. If the token fails to decode or the user does not exist, the system MUST respond 401 with body {errors:'Unauthorized'}.

**Legacy**: RULE-042 — `app/controllers/application_controller.rb:4-18` in `ApplicationController#authorize_request`

#### Scenario: Valid token and existing user
- **WHEN** a request to a protected endpoint carries a valid token whose user_id matches an existing user
- **THEN** that user becomes the current user and the request proceeds

#### Scenario: Malformed or expired token
- **WHEN** a request to a protected endpoint carries a token that fails to decode
- **THEN** the system responds 401 with {errors:'Unauthorized'}

#### Scenario: Deleted user
- **WHEN** a request to a protected endpoint carries a valid token whose user no longer exists
- **THEN** the system responds 401 with {errors:'Unauthorized'}

### Requirement: Public endpoints exempt from authentication (RULE-049)
The system SHALL NOT require authentication for login, user registration, profile show, or tag listing. Tag listing MUST return all tag names to any request.

**Legacy**: RULE-049 — `app/controllers/tags_controller.rb:2-6` in `TagsController.index`

#### Scenario: Tags without credentials
- **WHEN** a request without an Authorization header asks for the tag list
- **THEN** the system returns all tag names

#### Scenario: Other exempt endpoints
- **WHEN** a request without an Authorization header is sent to login, user registration, or profile show
- **THEN** the system does not reject it for lack of authentication
