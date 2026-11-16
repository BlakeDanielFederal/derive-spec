# Design

## Context

See proposal.md (Why, What Changes) for motivation and scope. This design covers only the constraints that shape the approach.

The legacy behavior is split across three layers, and the contract must hold across all of them:

- **Routing** (`config/routes.rb:11-12`): `POST` and `DELETE /api/articles/:slug/favorite` map to `articles#favorite` and `articles#unfavorite`. They are declared before the articles resource, so they take precedence over it.
- **Request handling** (`app/controllers/articles_controller.rb:57-67`): finds the article by slug, calls the model's favorite or unfavorite for the current user, and returns the article.
- **Article behavior** (`app/models/article.rb:24-30`): favorite adds the user to the article's favoriting users unless already included. Unfavorite removes the user from that list.

Idempotency is implemented in the model, not in the request layer. The current user is identified by existing mechanisms that this change does not touch (see proposal.md, Out of scope).

## Goals / Non-Goals

**Goals:**
- Make favorite and unfavorite behave identically however they are invoked: repeating a favorite or unfavorite never causes an error or a duplicate.
- Keep one place that owns the "already favorited" decision, so the request layer stays a thin adapter.
- Return the article after each action, as the legacy system does.

**Non-Goals:**
- Guaranteeing uniqueness at the storage level. This is unresolved (see Open Questions) and the specs do not require it.
- Favorite counts or favorited flags in listings.
- Changing how the current user is authenticated or how articles are looked up by slug.

## Decisions

**1. Idempotency is a domain-level rule, not a request-level rule.**
RULE-031 and RULE-032 place "ignore duplicate favorite" and "removing a non-member is a no-op" in the article behavior. RULE-026 only delegates to it. The rebuild keeps this split, so any caller (the endpoint or other code) gets the same guarantee.
- *Alternative:* check for an existing favorite in the request handler and return early. Rejected because it duplicates the rule in the layer RULE-026 says does not own it, and other callers would lose the guarantee.

**2. Favorite and unfavorite are two separate operations on one article-scoped resource, split by request method.**
RULE-036 defines `POST` to create and `DELETE` to retire. This is the right split because the two operations are not inverses of a single toggle. Each is idempotent on its own, so repeating a request is safe.
- *Alternative:* a single toggle endpoint. Rejected because the repeat-request outcome would then depend on current state, which contradicts the idempotent contract in RULE-031.

**3. The article is returned after both actions.**
RULE-026 requires the article in the response regardless of whether the action changed anything. A no-op therefore still returns the article normally, not an error.

**4. Route precedence is preserved.**
RULE-036 notes that the favorite routes are declared before the articles resource. The rebuild must make sure `/favorite` is matched as its own operation and not absorbed by a generic article route. This is a routing-order constraint, not a new behavior.

## Risks / Trade-offs

- [Concurrent duplicate favorites: the "unless already included" check is a read-then-write, so two simultaneous requests could both add the user] → Not resolved by the specs. Tracked in Open Questions; a uniqueness guarantee at the data level would close it if confirmed necessary.
- [Behavior depends on the model alone for idempotency] → Any new entry point must go through the model operation and not write the favorite list directly.
- [Route ordering is implicit] → Verify with a routing test that both favorite routes resolve to the favorite operations and not to the generic article routes.
- [Returning the article on a no-op hides that nothing changed] → Accepted, as it matches the legacy contract.

## Rule Details

- RULE-026 → Favorite / unfavorite article → app/controllers/articles_controller.rb:57-67
- RULE-031 → Favorite an article (idempotent) → app/models/article.rb:24-26
- RULE-032 → Unfavorite an article → app/models/article.rb:28-30
- RULE-036 → Article favorite/unfavorite toggling → config/routes.rb:11-12

## Open Questions

- RULE-026 (Medium confidence): Does the model prevent duplicate favorites at the data level, or only through the in-memory "unless already included" check? This matters under concurrent requests. The specs treat the model check as the contract.
- RULE-036 (Medium confidence): What is the observable outcome when a user favorites an article twice, or unfavorites one they never favorited? RULE-031 and RULE-032 imply a silent no-op. The exact response status and body for those cases have not been confirmed.
- Suspected defect, not confirmed: the favorite check and the add are separate steps (RULE-031). Under concurrent requests this could allow a duplicate if storage does not enforce uniqueness. A human should confirm with the legacy schema owners.
