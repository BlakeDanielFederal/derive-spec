<!-- exported by ds2 handoff from run run-20261116-035827 at 2026-11-16T04:24:14+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-authentication-and-token-security

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-006 — Login with email and password

Given: Email and password parameters
When: User is not found or password authentication fails
Then: 401 {error:'Unauthorized'}

Edge cases: Safe-navigation avoids error for unknown email; the same response for unknown email and wrong password
Citation: `app/controllers/authentication_controller.rb:4-13`
Anchor: AuthenticationController.login

## RULE-007 — Token signature and expiry verification

Given: A token string is presented for authentication
When: decode is called
Then: JWT.decode verifies the signature with the secret key and checks the exp claim by default, and the claims are returned as an indifferent-access hash

Edge cases: Only the payload (first element of the decoded result) is returned; the header is discarded; Keys can be read as strings or symbols
Citation: `app/controllers/concerns/json_web_token.rb:13-16`
Anchor: JsonWebToken.decode

## RULE-046 — Bearer token required for API access

Given: A request to any controller that does not skip authorization
When: The Authorization header token is missing/invalid (JWT::DecodeError) or the user id in it no longer exists
Then: Respond 401 with {errors:'Unauthorized'}

Edge cases: Missing header passes nil to decode; deleted user handled via RecordNotFound
Citation: `app/controllers/application_controller.rb:4-18`
Anchor: ApplicationController.authorize_request

## RULE-053 — Token expiry window

Given: A payload is to be turned into an authentication token
When: encode is called, with or without an explicit expiry
Then: the payload's exp claim is set to the expiry time as integer epoch seconds (default now + 48 hours) and the payload is signed into a JWT

Edge cases: A caller-supplied exp overrides the 48-hour default; The payload is mutated, so the caller's hash gains an exp key
Citation: `app/controllers/concerns/json_web_token.rb:8-11`
Anchor: JsonWebToken.encode

## RULE-054 — Public endpoints exempt from authentication

Given: Requests to login, tags#index, profiles#show, users#create
When: No token
Then: Request is processed without authentication

Edge cases: Articles index/show and comments index have no skip, so they require a token
Citation: `app/controllers/tags_controller.rb:2-2`
Anchor: TagsController
