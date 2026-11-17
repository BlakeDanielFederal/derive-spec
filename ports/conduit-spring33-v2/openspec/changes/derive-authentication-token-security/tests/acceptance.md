<!-- exported by ds2 handoff from run run-20261117-023154 at 2026-11-17T02:58:21+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-authentication-token-security

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-005 — Login with email and password

Given: An email and password
When: Login is called
Then: If the user exists and the password authenticates, a JWT for the user id is returned with 200 along with the user JSON. Otherwise 401 {error:'Unauthorized'}.

Edge cases: Unknown email and wrong password return the same 401 response. The safe-navigation operator handles a nil user.
Citation: `app/controllers/authentication_controller.rb:4-13`
Anchor: AuthenticationController.login

## RULE-006 — Token verification on decode

Given: A token string presented by a client
When: decode is called
Then: JWT.decode checks the signature against SECRET_KEY and checks the exp claim. If both pass, the claims are returned as an indifferent-access hash.

Edge cases: Claims can be read by string or symbol key; No rescue in this module. Rejection depends on the callers, which are not in the files read.
Citation: `app/controllers/concerns/json_web_token.rb:13-16`
Anchor: JsonWebToken.decode

## RULE-042 — Bearer token required for protected endpoints

Given: A request to any endpoint not exempted from authorization
When: The Authorization header is decoded and the user_id in it is looked up
Then: The user becomes the current user. If the token fails to decode or the user does not exist, the response is 401 {errors:'Unauthorized'}.

Edge cases: Missing header: nil is passed to decode, and the outcome depends on JsonWebToken.decode, which is outside this module. Deleted user: RecordNotFound gives 401. Malformed or expired token: JWT::DecodeError gives 401.
Citation: `app/controllers/application_controller.rb:4-18`
Anchor: ApplicationController#authorize_request

## RULE-047 — Token signing with the application secret

Given: A payload
When: A token is encoded
Then: The token is signed with the secret key base, using the JWT library's default algorithm (the code names none)

Edge cases: A nil secret becomes an empty string through to_s. Tokens would then be signed with an empty key and nothing would raise an error.
Citation: `app/controllers/concerns/json_web_token.rb:6-10`
Anchor: JsonWebToken.encode

## RULE-048 — Token lifetime of 48 hours

Given: A payload is to be turned into a token
When: No explicit expiry is passed to encode
Then: The expiry is set to 48 hours from now, stored as integer epoch seconds in the payload's exp claim

Edge cases: A caller-supplied expiry overrides the default; Any exp already in the payload is overwritten; The caller's payload hash is modified in place
Citation: `app/controllers/concerns/json_web_token.rb:8-9`
Anchor: JsonWebToken.encode

## RULE-049 — Public endpoints exempt from authentication

Given: Any request
When: Tags are requested
Then: All tag names are returned.

Edge cases: 
Citation: `app/controllers/tags_controller.rb:2-6`
Anchor: TagsController.index

## RULE-053 — Login endpoint

Given: A client with credentials
When: POST /api/auth/login
Then: authentication#login handles it

Edge cases: 
Citation: `config/routes.rb:6-6`
Anchor: scope :api
