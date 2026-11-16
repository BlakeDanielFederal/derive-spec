# Spec Delta

## Purpose

Defines which paths and methods the public API exposes, how resources are identified in those paths, how unmatched requests are handled, and the duplicate unprefixed resource routes. Client developers and downstream systems rely on this inventory of the route surface.

## ADDED Requirements

### Requirement: Unprefixed duplicate resources for comments, tags and articles (RULE-065)
The system SHALL route the standard seven resource actions (index, show, new, create, edit, update, destroy) for comments, tags and articles at unprefixed paths outside `/api`, including create, update and destroy for tags and comments.

**Legacy**: RULE-065 — `config/routes.rb:2-4` in `Rails.application.routes.draw`

#### Scenario: Unprefixed comments route matches
- **WHEN** a client calls a standard resource path under `/comments` with a method that matches one of the seven actions
- **THEN** the request is dispatched to the corresponding comments action

#### Scenario: Unprefixed tags write route matches
- **WHEN** a client sends a create, update or destroy request to a matching path under `/tags`
- **THEN** the request is dispatched to the corresponding tags action

#### Scenario: Unprefixed articles route matches
- **WHEN** a client calls a standard resource path under `/articles`
- **THEN** the request is dispatched to the corresponding articles action

#### Scenario: Articles identified differently on the two surfaces
- **WHEN** a client addresses an article through the unprefixed `/articles` route and through the `/api` articles route
- **THEN** the unprefixed route identifies the article by the default identifier and the `/api` route identifies it by slug

### Requirement: Public API route surface for auth, users and profiles (RULE-066)
The system SHALL dispatch a request under `/api` to the named action when its method and path match a declared route. Declared routes cover authentication login; user show, create, update and current-user; article favorite, unfavorite and feed; comment listing, creation and deletion; and profile show, follow and unfollow.

**Legacy**: RULE-066 — `config/routes.rb:5-23` in `Rails.application.routes.draw`

#### Scenario: Matching route is dispatched
- **WHEN** a client calls a method and path under `/api` that matches a declared route
- **THEN** the request is dispatched to the named action for that route

#### Scenario: Articles identified by slug
- **WHEN** a client addresses an article under `/api`
- **THEN** the article is identified in the path by its slug

#### Scenario: Profiles identified by username
- **WHEN** a client addresses a profile under `/api`
- **THEN** the profile is identified in the path by its username

#### Scenario: Users limited to show and create
- **WHEN** a client uses the standard user resource routes under `/api`
- **THEN** only the show and create actions are routed for that resource

#### Scenario: Unmatched route
- **WHEN** a client calls a method and path that matches no declared route
- **THEN** the system responds with the standard not-found routing error
