<!-- exported by ds2 handoff from run run-20261116-035827 at 2026-11-16T04:24:14+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-user-account-management

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-008 — User registration

Given: user params
When: Model validation fails
Then: 422 {errors}

Edge cases: Uniqueness/format rules are in the model (out of scope)
Citation: `app/controllers/users_controller.rb:8-16`
Anchor: UsersController.create

## RULE-029 — Update own account

Given: Authenticated user
When: Update validation fails
Then: 422 with errors

Edge cases: Password can be changed here with no current password check
Citation: `app/controllers/users_controller.rb:18-24`
Anchor: UsersController.custom_update

## RULE-033 — Deleting a user deletes their articles and comments

Given: A user with articles and comments
When: The user is destroyed
Then: Their articles and comments are destroyed

Edge cases: none
Citation: `app/models/user.rb:22-23`
Anchor: User

## RULE-056 — User public representation limited to safe fields

Given: A user
When: The user is serialized
Then: Output contains only email, username, bio and image

Edge cases: none
Citation: `app/models/user.rb:37-39`
Anchor: User#as_json
