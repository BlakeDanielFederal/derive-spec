<!-- exported by ds2 handoff from run run-20261117-133415 at 2026-11-17T13:58:37+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-follow-relationships-and-profiles

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-021 — Follow a user

Given: Current user and target user
When: Follow is called
Then: Add the target to following unless already present; the response shows following status

Edge cases: Idempotent. There is no guard against following oneself. The DB has no unique index on the pair and both columns are nullable.
Citation: `app/models/user.rb:29-31`
Anchor: User#follow

## RULE-022 — Unfollow a user

Given: Current user and target user
When: Unfollow is called
Then: Remove the follow link; no error if it did not exist

Edge cases: Idempotent
Citation: `app/models/user.rb:33-35`
Anchor: User#unfollow

## RULE-037 — Profile lookup and follow endpoints

Given: A username in the URL
When: show, follow or unfollow is called
Then: Return username, bio, image and following. show always returns following=false, even for an authenticated follower. follow and unfollow return the actual state after the change.

Edge cases: The profile show endpoint skips authentication, so there is no current user to compute follow status.
Citation: `app/controllers/profiles_controller.rb:2-19`
Anchor: ProfilesController

## RULE-031 — Feed of followed users' articles

Given: An authenticated user
When: they request the feed
Then: Articles whose user is in @current_user.followers are returned, newest first

Edge cases: No pagination
Citation: `app/controllers/articles_controller.rb:15-19`
Anchor: ArticlesController#feed
