# Proposal

## Why

The rebuilt system needs a defined social graph: users must be able to follow and unfollow one another, see that relationship on profiles, and read a feed built from it. The legacy behavior is undocumented and has several unclear points (self-follow, profile follow status, feed direction). This change records the observed behavior as contracts and marks the open questions, so the rebuild does not copy defects by accident.

## What Changes

- Users can follow another user. The operation is idempotent and the response shows the resulting following status (RULE-021). The legacy system does not block a user from following themselves, and it does not prevent duplicate follow links under concurrent requests. Both points are open questions for the business to settle.
- Users can unfollow another user. The operation is idempotent and raises no error if no follow link exists (RULE-022).
- Profile endpoints return username, bio, image and following status for a given username (RULE-037):
  - Viewing a profile always reports following as false, even for an authenticated follower, because that endpoint does not identify the caller.
  - Follow and unfollow return the actual following state after the change.
  - An unknown username is not handled cleanly in the legacy system (it produces a server error rather than not-found). This is recorded as a suspected defect.
- An authenticated user can request a feed of articles from related users, newest first, with no pagination (RULE-031). The legacy system builds the feed from the user's followers rather than the users they follow. This is a suspected defect and needs confirmation before it is specified as intended.
- Out of scope: authentication and token handling, article creation and storage, database schema and indexing, routing, serialization format, and UI. These are plumbing or belong to other capabilities.

## Capabilities

### New Capabilities
- `social/following`: Follow and unfollow relationships between users, the profile lookup and follow endpoints that expose them, and the feed of articles derived from those relationships (RULE-021, RULE-022, RULE-031, RULE-037).

### Modified Capabilities
<!-- None. No existing specs are changed. -->

## Impact

- Behavior contracts for the follow, unfollow, profile and feed operations in the legacy user, profile and article code. Citations: app/models/user.rb:29-35, app/controllers/profiles_controller.rb:2-19, app/controllers/articles_controller.rb:15-19.
- Open questions for business owners, carried into design.md:
  - Should self-follow be blocked?
  - Should profile view report the real following status when a valid token is supplied?
  - Should an unknown username return not-found?
  - Does the feed use the users the current user follows, or the users who follow them?
- No new external dependencies.
