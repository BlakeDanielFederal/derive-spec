# Proposal

## Why

Users of the platform need to express interest in articles by favoriting and unfavoriting them, and to see that engagement reflected on each article. The rebuilt system needs an explicit behavior contract for this, derived from the legacy system, so favorite semantics (idempotency, per-user state, counts) are preserved and verifiable.

## What Changes

- Add the ability for an authenticated user to favorite an article identified by its slug. Favoriting is idempotent: favoriting an already-favorited article leaves it unchanged (RULE-022, RULE-029, RULE-034).
- Add the ability for an authenticated user to unfavorite an article. Unfavoriting an article the user has not favorited does nothing (RULE-022, RULE-030, RULE-034).
- After a favorite or unfavorite, return the article as seen by the acting user (RULE-022).
- Define the article's representation with favorite data: it reports whether the current user has favorited it (false when there is no current user), the total number of favorites, and the list of tag names. Internal identifiers (the article's own id and its author's user id) are excluded (RULE-002).
- Open questions are recorded in design.md rather than in requirements: whether authentication is required for favorite and unfavorite (RULE-034), whether idempotency is also enforced by a uniqueness guarantee (RULE-022), and the suspected defect that an unknown slug results in a server error instead of a not-found response (RULE-022).

**Out of scope:** the wider article lifecycle (create, update, delete, listing, feed), user accounts and authentication mechanics, tagging management, routing and framework plumbing, persistence and infrastructure, and UI presentation.

## Capabilities

### New Capabilities
- `engagement/favorites`: Favoriting and unfavoriting articles, idempotent per-user favorite state, and the article representation carrying favorited flag, favorites count and tag list (RULE-002, RULE-022, RULE-029, RULE-030, RULE-034).

### Modified Capabilities

None.

## Impact

- **APIs:** `POST` and `DELETE` on an article's favorite endpoint, addressed by article slug; the article JSON representation gains/defines `favorited`, `favoritesCount` and `tagList` fields and omits internal ids.
- **Data:** the association between users and articles that records favorites.
- **Specs:** creates `specs/engagement/favorites/spec.md`.
- **Dependencies:** relies on authenticated user identity and article lookup by slug, both specified elsewhere.
