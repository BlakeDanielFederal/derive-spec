# Spec Delta

## Purpose

Defines the social graph between users: following and unfollowing, the profile endpoints that expose follow status, and the feed of articles derived from those relationships. Clients of the profile, follow and feed operations rely on it.

## ADDED Requirements

### Requirement: Follow a user (RULE-021)
When a current user follows a target user, the system SHALL add the target to the current user's followed users unless already present. The response MUST show the following status. Repeating the operation MUST NOT change the outcome.

**Legacy**: RULE-021 — `app/models/user.rb:29-31` in `User#follow`

#### Scenario: Follow a user not yet followed
- **WHEN** the current user follows a target user they do not yet follow
- **THEN** the target user is added to the current user's followed users
- **AND** the response shows following as true

#### Scenario: Follow a user already followed
- **WHEN** the current user follows a target user they already follow
- **THEN** no additional follow is recorded by the operation
- **AND** the response shows following as true

### Requirement: Unfollow a user (RULE-022)
When a current user unfollows a target user, the system SHALL remove the follow link between them. The system MUST NOT raise an error if no follow link existed.

**Legacy**: RULE-022 — `app/models/user.rb:33-35` in `User#unfollow`

#### Scenario: Unfollow a followed user
- **WHEN** the current user unfollows a target user they follow
- **THEN** the follow link is removed

#### Scenario: Unfollow a user not followed
- **WHEN** the current user unfollows a target user they do not follow
- **THEN** the operation completes without error
- **AND** no follow link exists between them

### Requirement: Profile lookup and follow endpoints (RULE-037)
Given a username, the profile show, follow and unfollow endpoints SHALL return the username, bio, image and following status. Show MUST always report following as false, even for an authenticated follower, because it does not identify the caller. Follow and unfollow MUST return the actual following state after the change.

**Legacy**: RULE-037 — `app/controllers/profiles_controller.rb:2-19` in `ProfilesController`

#### Scenario: View a profile
- **WHEN** a profile is requested by username through the show endpoint
- **THEN** the response contains username, bio and image
- **AND** following is false

#### Scenario: View a profile as an authenticated follower
- **WHEN** an authenticated user who follows the target requests the target's profile through the show endpoint
- **THEN** following is false

#### Scenario: Follow through the profile endpoint
- **WHEN** an authenticated user calls the follow endpoint for a username
- **THEN** the response contains username, bio and image
- **AND** following is true

#### Scenario: Unfollow through the profile endpoint
- **WHEN** an authenticated user calls the unfollow endpoint for a username
- **THEN** the response contains username, bio and image
- **AND** following is false

### Requirement: Feed of followed users' articles (RULE-031)
When an authenticated user requests the feed, the system SHALL return the articles whose author is in that user's followers association, ordered newest first. The feed MUST NOT be paginated.

**Legacy**: RULE-031 — `app/controllers/articles_controller.rb:15-19` in `ArticlesController#feed`

#### Scenario: Request the feed
- **WHEN** an authenticated user requests the feed
- **THEN** the response contains the articles whose author is in the user's followers association
- **AND** the articles are ordered newest first
- **AND** all matching articles are returned without pagination
