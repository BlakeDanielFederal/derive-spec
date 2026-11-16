# Proposal

## Why

The legacy system lets users build a social graph by following and unfollowing other users and by viewing public profiles, but this behavior is not captured as a durable, testable contract. The rebuilt system needs an explicit following capability so that relationship changes, duplicate handling and the reported following status are specified and verifiable, and so that open questions (self-follow, unknown users) are recorded rather than silently inherited.

## What Changes

- Introduce a following capability covering how an authenticated user starts and stops following another user, identified by username.
  - Following a user adds them to the follower's followed set unless already present; a repeated follow is ignored and creates no duplicate (RULE-034).
  - Unfollowing removes the target from the followed set, and the system can report whether one user follows another (RULE-034).
  - Following and unfollowing via a profile's username creates or removes the relationship and returns the resulting following status, computed from the stored relationship (RULE-028, RULE-037).
  - The follow action is created by a POST and the unfollow action by a DELETE on the same profile follow address (RULE-037).
- Specify the public profile view: it always reports the viewer as not following, even for an authenticated follower, because the viewer is never identified on that view (RULE-068).
- Record the legacy behavior for unknown usernames and self-follow as observed, without making it a requirement:
  - Unknown username yields a server error rather than a clean not-found response (RULE-028).
  - Nothing prevents a user from following themselves (RULE-028, RULE-034).
  - These are open questions for design.md, pending SME decision. No SHALL text will be written for them.
- **Out of scope**: authentication and token handling, user registration and account management, profile content fields, article feeds filtered by followed users, routing and framework plumbing, persistence infrastructure, and any UI.

## Capabilities

### New Capabilities
- `engagement/following`: Follow and unfollow relationships between users, duplicate-follow handling, following-status reporting, and the public profile view's following flag (RULE-028, RULE-034, RULE-037, RULE-068).

### Modified Capabilities

None. No existing specs are changed by this derivation.

## Impact

- **Legacy code traced**: the profiles request handling (follow, unfollow and show actions), the user relationship logic (follow, unfollow and membership check) and the route definitions for the profile follow address.
- **APIs**: profile follow (POST) and unfollow (DELETE) at the per-username follow address, and the public profile view's following flag.
- **Data**: the follower-to-following relationship store between users.
- **Specs**: adds `specs/engagement/following/spec.md`. Suspected defects (self-follow, unknown user handling, always-false following flag) and SME questions are documented in design.md only.
- **Dependencies**: relies on an existing authenticated-user concept, which is outside this change.
