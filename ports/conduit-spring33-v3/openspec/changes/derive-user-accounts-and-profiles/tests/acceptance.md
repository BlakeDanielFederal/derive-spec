<!-- exported by ds2 handoff from run run-20261117-133415 at 2026-11-17T13:58:37+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-user-accounts-and-profiles

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-016 — Update own profile

Given: An authenticated user and a user payload
When: Update validation passes
Then: Respond 200 with the updated user; else 422 with the errors

Edge cases: Only the current user can be updated (no id parameter)
Citation: `app/controllers/users_controller.rb:18-24`
Anchor: UsersController#custom_update

## RULE-020 — Cascade deletion of user content

Given: A user is destroyed
When: Destroy runs
Then: Their articles and comments are destroyed

Edge cases: Follower join rows are removed by the habtm association. No delete-user endpoint exists in the files read.
Citation: `app/models/user.rb:22-23`
Anchor: User

## RULE-038 — Unauthenticated sign-up

Given: A user payload
When: Validation passes
Then: Create the user and respond 201 with the user as JSON (root key, public fields only); on failure respond 422 with {errors}

Edge cases: A missing :user key raises ParameterMissing (400 by default). The response includes a location header for the new user.
Citation: `app/controllers/users_controller.rb:2-16`
Anchor: UsersController.create

## RULE-039 — Public user serialization

Given: A user serialized to JSON
When: as_json is called
Then: Only email, username, bio and image are output

Edge cases: 
Citation: `app/models/user.rb:37-39`
Anchor: User#as_json

## RULE-043 — Current user view

Given: A valid token
When: The current-user endpoint is called
Then: Return email, username, bio and image

Edge cases: 
Citation: `app/controllers/users_controller.rb:4-6`
Anchor: UsersController#current
