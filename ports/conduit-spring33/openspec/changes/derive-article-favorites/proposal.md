# Proposal

## Why

Users of the platform need a way to signal appreciation for articles and to withdraw that signal later. The legacy system provides this as article favoriting, but the behavior is spread across the request-handling, article-data and routing layers and has never been stated as a single contract. The rebuilt system needs it written down so it can be implemented and verified consistently.

## What Changes

- Introduce the ability for an authenticated user to favorite an article identified by its slug. The article is returned after the action (RULE-026, RULE-036).
- Introduce the ability for a user to remove a favorite from an article identified by its slug. The article is returned after the action (RULE-026, RULE-036).
- Favoriting is idempotent. If the user has already favorited the article, a repeat request is ignored and does not create a duplicate favorite (RULE-031).
- Unfavoriting a user who has not favorited the article is a no-op and causes no change (RULE-032).
- Expose favorite and unfavorite as two operations on the same article-scoped endpoint. Creating the favorite and retiring it are separate request methods (RULE-036).
- Open questions are recorded in design.md, not in the requirements. They are whether duplicate favorites are prevented at the data level (RULE-026) and what the outcome is for repeated or never-made favorites (RULE-036).

### Out of scope

- Authentication and session handling, including how the current user is identified.
- Article creation, editing, listing and retrieval, other than the article being returned after a favorite action.
- Favorite counts or favorited flags in article listings, unless they are covered by another change.
- Storage, persistence mechanics, routing infrastructure, and UI presentation.

## Capabilities

### New Capabilities
- `engagement/favorites`: A user can favorite and unfavorite an article by slug. Favoriting is idempotent and unfavoriting a non-favorite is a no-op (RULE-026, RULE-031, RULE-032, RULE-036).

### Modified Capabilities

None.

## Impact

- **Behavior contract:** adds one new spec, `specs/engagement/favorites/spec.md`, with requirements derived from RULE-026, RULE-031, RULE-032 and RULE-036.
- **API surface:** two operations on the article favorite endpoint, one to create and one to remove a favorite, both keyed by article slug.
- **Legacy sources traced:** the article request handling (`app/controllers/articles_controller.rb:57-67`), the article data behavior (`app/models/article.rb:24-30`) and the route declarations (`config/routes.rb:11-12`).
- **Dependencies:** relies on existing user identification and on article lookup by slug. Neither is changed here.
