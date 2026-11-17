# Proposal

## Why

The legacy system lets users view other users' profiles and follow or unfollow them, but this social-graph behavior is not yet captured as a behavior contract for the rebuilt system. Deriving it now gives the rebuild a traceable, verifiable definition of profile viewing and following, including the legacy quirks that need a decision.

## What Changes

- Introduce a profile view by username that returns the username, bio, image and a following flag (RULE-025, RULE-035).
- Introduce follow and unfollow actions on a profile by username. Each changes the relationship and returns the current following status (RULE-025, RULE-035).
- Following is idempotent. Following someone already followed changes nothing (RULE-032).
- Unfollowing removes the relationship (RULE-033).
- Define a check for whether one user follows another (RULE-059).
- Expose these behaviors through the profile view route (GET) and the follow routes (POST to follow, DELETE to unfollow), all keyed by username (RULE-035).
- Legacy quirks are recorded in design.md, not in requirement text, and need a decision before the rebuild commits to them:
  - The profile view always reports following as false, even for a follower.
  - An unknown username causes a server error instead of a not-found response.
  - Nothing blocks following yourself.

**Out of scope:** authentication and session plumbing, persistence and database infrastructure, serialization and framework details, UI presentation, and other social features (articles feed, favorites, comments).

## Capabilities

### New Capabilities
- `social/profiles-following`: Viewing a user profile by username and following or unfollowing users. This covers idempotent follow, unfollow, the follow check, and the profile and follow routes (RULE-025, RULE-032, RULE-033, RULE-035, RULE-059).

### Modified Capabilities
<!-- None. No existing spec requirements change. -->

## Impact

- New delta spec: `specs/social/profiles-following/spec.md`.
- Legacy sources traced: the profiles controller (`app/controllers/profiles_controller.rb:5-19`), the user model's follow, unfollow and follow-check behavior (`app/models/user.rb:25-35`), and the profile routes (`config/routes.rb:19-23`).
- API surface: `GET /api/profiles/:username`, `POST /api/profiles/:username/follow` and `DELETE /api/profiles/:username/follow`.
- Open questions for SMEs, such as the real following status for a logged-in viewer and how to handle self-follow and unknown usernames, are carried in design.md.
