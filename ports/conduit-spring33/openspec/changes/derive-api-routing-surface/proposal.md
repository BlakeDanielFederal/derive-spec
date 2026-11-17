# Proposal

## Why

The legacy system's route definitions are the only complete inventory of what the public API exposes. That inventory is not yet captured as a behavior contract. It includes a second, unprefixed set of full-CRUD resources that duplicates parts of the `/api` surface and may expose write operations outside the intended API contract. Recording the surface now lets the rebuild decide deliberately which routes to carry forward instead of copying them by accident.

## What Changes

- Document the public API route surface under `/api`. A request whose method and path match a declared route is dispatched to the named action. This covers authentication login, user show, create, update and current-user, article favorite, unfavorite and feed, comment listing, creation and deletion, and profile show, follow and unfollow (RULE-066).
- Document how resources are identified. Articles are identified by slug, profiles by username, and users are limited to show and create (RULE-066).
- Document that requests matching no declared route fall through to a standard not-found response (RULE-066).
- Document the duplicate unprefixed resources. Comments, tags and articles are also routed outside `/api` with the standard seven actions, including create, update and destroy for tags and comments (RULE-065).
- Record that articles are identified differently on the two surfaces. The unprefixed route uses the default identifier and the `/api` route uses the slug (RULE-065).
- Flag, without resolving, the open question of whether the unprefixed routes are intentionally public and whether they are authorized. This belongs in design.md, not in requirement text (RULE-065).
- No breaking changes. This change derives specifications from existing behavior and does not alter it.

## Capabilities

### New Capabilities
- `platform/api-routing`: Which paths and methods the public API exposes, how resources are identified in those paths, how unmatched requests are handled, and the duplicate unprefixed resource routes (RULE-065, RULE-066).

### Modified Capabilities

None.

## Impact

- **Affected code**: The route definitions file (`config/routes.rb:2-23`) is the sole source of these rules.
- **APIs**: The public HTTP surface under `/api` and the unprefixed `/comments`, `/tags` and `/articles` routes.
- **Open questions (design.md)**: Whether the unprefixed routes are intentional, and whether the controllers behind them enforce authorization. RULE-066 priority is also to be confirmed with an SME, since the route map itself enforces no control.
- **Out of scope**: Authentication and authorization enforcement, which belongs to controller-level rules. Also out of scope are controller behavior, request and response payloads, and infrastructure and plumbing such as the web server and framework configuration.
