<!-- exported by ds2 handoff from run run-20261117-133415 at 2026-11-17T13:58:37+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-authentication-and-session-tokens

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-001 — Token lifetime

Given: A login
When: A token is issued
Then: exp = now + 48 hours, as epoch seconds, in the payload; signed with the application secret (library-default HMAC algorithm)

Edge cases: Expiry is enforced at decode by the JWT library, which raises on expired tokens
Citation: `app/controllers/concerns/json_web_token.rb:8-11`
Anchor: JsonWebToken.encode

## RULE-004 — Bearer token required on protected endpoints

Given: A request to any endpoint not exempted from authorization
When: The Authorization header token is missing, undecodable, badly signed, expired, or names a user that no longer exists
Then: Respond 401 with {errors:'Unauthorized'}; otherwise the user is loaded as the current user

Edge cases: Deleted user (RecordNotFound) and JWT::DecodeError both give 401. A missing header passes nil to decode, which is assumed to raise a JWT::DecodeError.
Citation: `app/controllers/application_controller.rb:4-18`
Anchor: ApplicationController.authorize_request

## RULE-005 — Login with email and password

Given: An email and password
When: A user with that email exists and the password authenticates
Then: Respond 200 with the user's email, username, bio and image plus a token; otherwise respond 401 with {error:'Unauthorized'}

Edge cases: An unknown email gives the same 401 as a wrong password because of the safe-navigation operator, so account existence is not revealed. Email lookup is exact and case-sensitive.
Citation: `app/controllers/authentication_controller.rb:4-13`
Anchor: AuthenticationController.login

## RULE-041 — API routes and auth surface

Given: A client calls /api
When: The path matches a route
Then: It is dispatched to the listed controller action

Edge cases: There is no update or destroy route for users. Comments can be created and deleted but not edited under the API scope.
Citation: `config/routes.rb:5-26`
Anchor: Rails.application.routes.draw
