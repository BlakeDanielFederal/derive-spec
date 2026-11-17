<!-- exported by ds2 handoff from run run-20261117-023154 at 2026-11-17T02:58:21+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-profiles-following

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-025 — Profile view, follow and unfollow

Given: A username
When: A profile is viewed, followed or unfollowed
Then: Show always reports following:false. Follow and unfollow change the relationship and return the current following status.

Edge cases: 
Citation: `app/controllers/profiles_controller.rb:5-19`
Anchor: ProfilesController.show/follow/unfollow

## RULE-032 — Follow user idempotent

Given: Two users
When: A follows B
Then: B is added to A's following unless already there

Edge cases: Following twice does nothing.
Citation: `app/models/user.rb:29-31`
Anchor: User#follow

## RULE-033 — Unfollow user

Given: A follows B
When: A unfollows B
Then: The relationship is removed

Edge cases: none
Citation: `app/models/user.rb:33-35`
Anchor: User#unfollow

## RULE-035 — Profile view and follow/unfollow

Given: A username
When: GET /api/profiles/:username, or POST or DELETE /api/profiles/:username/follow
Then: profiles#show, follow or unfollow runs

Edge cases: 
Citation: `config/routes.rb:19-23`
Anchor: scope :profiles

## RULE-059 — Follow check

Given: Two users
When: checked
Then: Returns following.include?(user)

Edge cases: none
Citation: `app/models/user.rb:25-27`
Anchor: User#does_follow_another_user
