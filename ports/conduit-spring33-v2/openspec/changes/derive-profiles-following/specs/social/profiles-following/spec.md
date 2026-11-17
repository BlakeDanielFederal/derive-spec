# Spec Delta

## Purpose

Defines how users view other users' profiles by username and how they follow or unfollow one another. Clients of the social graph rely on it for profile data and for the follow relationship between users.

## ADDED Requirements

### Requirement: Profile view returns profile fields (RULE-025)
The system SHALL return a user's username, bio, image and following flag when a profile is viewed by username. The profile view SHALL report following as false.

**Legacy**: RULE-025 — `app/controllers/profiles_controller.rb:5-19` in `ProfilesController.show/follow/unfollow`

#### Scenario: View a profile
- **WHEN** a profile is requested by username
- **THEN** the response contains username, bio, image and following
- **AND** following is false

### Requirement: Follow and unfollow return current following status (RULE-025)
The system SHALL change the follow relationship when a profile is followed or unfollowed by username, and SHALL return the profile fields with the current following status.

**Legacy**: RULE-025 — `app/controllers/profiles_controller.rb:5-19` in `ProfilesController.show/follow/unfollow`

#### Scenario: Follow a profile
- **WHEN** a profile is followed by username
- **THEN** the relationship is created
- **AND** the response contains username, bio, image and the current following status

#### Scenario: Unfollow a profile
- **WHEN** a profile is unfollowed by username
- **THEN** the relationship is removed
- **AND** the response contains username, bio, image and the current following status

### Requirement: Follow is idempotent (RULE-032)
The system SHALL add user B to user A's following when A follows B, unless B is already followed by A, in which case nothing changes.

**Legacy**: RULE-032 — `app/models/user.rb:29-31` in `User#follow`

#### Scenario: Follow a new user
- **WHEN** user A follows user B and A does not yet follow B
- **THEN** B is added to A's following

#### Scenario: Follow twice
- **WHEN** user A follows user B and A already follows B
- **THEN** A's following is unchanged and B appears once

### Requirement: Unfollow removes the relationship (RULE-033)
The system SHALL remove the relationship when user A unfollows user B whom A follows.

**Legacy**: RULE-033 — `app/models/user.rb:33-35` in `User#unfollow`

#### Scenario: Unfollow a followed user
- **WHEN** user A follows user B and then unfollows B
- **THEN** B is no longer in A's following

### Requirement: Profile routes keyed by username (RULE-035)
The system SHALL expose profile view as GET /api/profiles/:username, follow as POST /api/profiles/:username/follow, and unfollow as DELETE /api/profiles/:username/follow.

**Legacy**: RULE-035 — `config/routes.rb:19-23` in `scope :profiles`

#### Scenario: GET profile route
- **WHEN** GET /api/profiles/:username is requested
- **THEN** the profile view runs

#### Scenario: POST follow route
- **WHEN** POST /api/profiles/:username/follow is requested
- **THEN** the follow action runs

#### Scenario: DELETE follow route
- **WHEN** DELETE /api/profiles/:username/follow is requested
- **THEN** the unfollow action runs

### Requirement: Follow check (RULE-059)
The system SHALL report whether one user follows another by checking whether the other user is in the first user's following.

**Legacy**: RULE-059 — `app/models/user.rb:25-27` in `User#does_follow_another_user`

#### Scenario: User follows another
- **WHEN** the check is made for user A and user B and A follows B
- **THEN** the result is true

#### Scenario: User does not follow another
- **WHEN** the check is made for user A and user B and A does not follow B
- **THEN** the result is false
