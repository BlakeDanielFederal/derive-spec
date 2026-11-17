# Spec Delta

## Purpose

Defines how users build a social graph by following and unfollowing other users by username, how duplicate follows are handled, and how the following status is reported on follow actions and the public profile view. Client applications and downstream features rely on it.

## ADDED Requirements

### Requirement: Follow adds target once and unfollow removes target (RULE-034)
The system SHALL add the target user to the follower's followed set when a follow occurs, unless the target is already in that set, in which case the repeated follow MUST be ignored and create no duplicate. Unfollowing SHALL remove the target from the followed set, and the system MUST be able to report whether one user follows another.

**Legacy**: RULE-034 — `app/models/user.rb:25-35` in `User#follow / User#unfollow / User#does_follow_another_user`

#### Scenario: First follow adds the target
- **WHEN** a user follows another user they do not yet follow
- **THEN** the target is added to the user's followed set
- **THEN** the system reports that the user follows the target

#### Scenario: Repeated follow is ignored
- **WHEN** a user follows a user they already follow
- **THEN** no duplicate relationship is created
- **THEN** the user's followed set is unchanged

#### Scenario: Unfollow removes the target
- **WHEN** a user unfollows a user they currently follow
- **THEN** the target is removed from the user's followed set
- **THEN** the system reports that the user does not follow the target

### Requirement: Profile follow and unfollow change the relationship and report status (RULE-028)
When an authenticated user follows or unfollows a target identified by username, the system SHALL create or remove the follow relationship and MUST return the following status computed from the stored relationship.

**Legacy**: RULE-028 — `app/controllers/profiles_controller.rb:9-19` in `ProfilesController.follow/unfollow`

#### Scenario: Follow via profile username
- **WHEN** an authenticated user follows a target by username
- **THEN** the follow relationship is created
- **THEN** the response reports following as true, computed from the stored relationship

#### Scenario: Unfollow via profile username
- **WHEN** an authenticated user unfollows a target by username
- **THEN** the follow relationship is removed
- **THEN** the response reports following as false, computed from the stored relationship

### Requirement: Follow and unfollow are exposed as POST and DELETE on the profile follow address (RULE-037)
The system SHALL create the follow relationship when a POST is made to /api/profiles/:username/follow and MUST remove it when a DELETE is made to the same address.

**Legacy**: RULE-037 — `config/routes.rb:19-23` in `Rails.application.routes.draw`

#### Scenario: POST creates the relationship
- **WHEN** an authenticated user sends POST to /api/profiles/:username/follow for an existing username
- **THEN** the follow relationship to that user is created

#### Scenario: DELETE removes the relationship
- **WHEN** an authenticated user sends DELETE to /api/profiles/:username/follow for an existing username
- **THEN** the follow relationship to that user is removed

### Requirement: Public profile view always reports not following (RULE-068)
The system SHALL report following as false on the public profile view, including when the viewer is authenticated and follows the profile's user.

**Legacy**: RULE-068 — `app/controllers/profiles_controller.rb:5-7` in `ProfilesController.show`

#### Scenario: Anonymous viewer
- **WHEN** an unauthenticated viewer requests a profile by username
- **THEN** the profile is returned with following false

#### Scenario: Authenticated follower views profile
- **WHEN** an authenticated user who follows the profile's user requests that profile by username
- **THEN** the profile is returned with following false
