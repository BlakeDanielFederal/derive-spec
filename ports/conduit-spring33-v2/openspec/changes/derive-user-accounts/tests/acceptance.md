<!-- exported by ds2 handoff from run run-20261117-023154 at 2026-11-17T02:58:21+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-user-accounts

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-016 — User email and username unique on create

Given: A new user
When: the email or username already exists
Then: Create fails validation

Edge cases: none
Citation: `app/models/user.rb:8-8`
Anchor: User

## RULE-020 — User deletion cascades

Given: A user is destroyed
When: destroy runs
Then: Their articles and comments are destroyed too

Edge cases: none
Citation: `app/models/user.rb:22-23`
Anchor: User

## RULE-026 — Current user view and self-update

Given: An authenticated user
When: They view or update their account
Then: The user is returned. An update that passes validation is saved. A failed update returns 422 with the errors.

Edge cases: The update targets @current_user only, so no other user can be edited.
Citation: `app/controllers/users_controller.rb:4-24`
Anchor: UsersController.current/custom_update

## RULE-027 — User registration

Given: User details
When: Registration is posted
Then: The user is saved and returned with 201. If validation fails, the response is 422 {errors}.

Edge cases: Validation rules such as uniqueness and password strength live in the model, which is out of scope.
Citation: `app/controllers/users_controller.rb:8-16`
Anchor: UsersController.create

## RULE-039 — Cascading deletion is not defined for users and articles

Given: A user or article is retired
When: Deletion is attempted
Then: Deletion is blocked by the foreign keys if dependent articles or comments exist. The join rows in articles_tags, articles_users and followers have no constraints, so they are left behind.

Edge cases: Application-level dependent: :destroy may handle this, but it is outside this module.
Citation: `db/schema.rb:74-76`
Anchor: module level

## RULE-050 — User JSON exposes only public profile fields

Given: A user
When: serialized
Then: Only email, username, bio and image are included

Edge cases: none
Citation: `app/models/user.rb:37-39`
Anchor: User#as_json

## RULE-054 — User registration and profile lookup; only show and create

Given: A request to /api/users
When: POST /api/users or GET /api/users/:id
Then: users#create or users#show runs

Edge cases: Other actions on this resource are not routed.
Citation: `config/routes.rb:7-7`
Anchor: scope :api

## RULE-055 — Current user read and update

Given: An authenticated client
When: GET or PUT /api/user
Then: users#current or users#custom_update runs

Edge cases: PATCH isn't routed for update. Only PUT is.
Citation: `config/routes.rb:8-9`
Anchor: scope :api
