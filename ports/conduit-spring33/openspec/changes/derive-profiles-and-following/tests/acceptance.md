<!-- exported by ds2 handoff from run run-20261116-035827 at 2026-11-16T04:24:14+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-profiles-and-following

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-028 — Profile follow/unfollow

Given: Authenticated user and target username
When: follow/unfollow
Then: Relationship changed and following flag computed from the model

Edge cases: Unknown username gives nil @user and error (500); no self-follow guard
Citation: `app/controllers/profiles_controller.rb:9-19`
Anchor: ProfilesController.follow/unfollow

## RULE-034 — Follow and unfollow users

Given: Two users
When: follow is called
Then: The target is added to following unless already there. unfollow removes the target. does_follow_another_user reports membership.

Edge cases: Duplicate follow ignored
Citation: `app/models/user.rb:25-35`
Anchor: User#follow / User#unfollow / User#does_follow_another_user

## RULE-037 — Follow/unfollow profile lifecycle

Given: A username
When: POST or DELETE /api/profiles/:username/follow is called
Then: profiles#follow creates the follow relationship and profiles#unfollow removes it

Edge cases: The scope :profiles block does not add the /profiles prefix to the path, so ':username' is the only segment after /api/profiles
Citation: `config/routes.rb:19-23`
Anchor: Rails.application.routes.draw

## RULE-068 — Public profile always shows not following

Given: A username
When: Profile shown
Then: following is false, even for an authenticated follower

Edge cases: none
Citation: `app/controllers/profiles_controller.rb:5-7`
Anchor: ProfilesController.show
