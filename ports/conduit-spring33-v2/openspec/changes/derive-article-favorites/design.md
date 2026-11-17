# Design

## Context

See proposal.md (Why, What Changes) for motivation. This design covers the `engagement/favorites` capability, derived from the legacy Rails application.

Current legacy behavior that shapes the approach:

- Favorite state lives on the Article model as a many-to-many association between articles and users (`users`). The model exposes `favorite` and `unfavorite` operations (app/models/article.rb:24-30).
- The controller delegates to the model and then renders the article from the acting user's viewpoint (app/controllers/articles_controller.rb:57-67).
- Favorite and unfavorite are exposed as `POST` and `DELETE /api/articles/:slug/favorite`, declared before the articles resource (config/routes.rb:11-12).
- The article JSON is built in the model's `as_json`, which depends on an optional current user (app/models/article.rb:32-39).

Constraints: authentication mechanics and slug lookup are specified elsewhere. This capability relies on them and does not redefine them.

## Goals / Non-Goals

**Goals:**
- Preserve favorite semantics: idempotent favorite, no-op unfavorite of a non-favorite, per-user state, and an accurate count.
- Keep the article representation per viewer: `favorited` depends on the current user, and `favoritesCount` is the total across all users.
- Keep favorite rules in the domain model, not in the transport layer, so any caller gets the same behavior.

**Non-Goals:**
- Resolving the open questions below by guessing. They are recorded, not decided.
- Redesigning the wider article lifecycle, listings or feeds.
- Defining the storage technology or schema beyond the need for a user-article association.

## Decisions

1. **Idempotency is enforced in the domain operation.** Favoriting adds the user only if absent (RULE-029), and unfavoriting removes the user, doing nothing for a non-member (RULE-030). The rules require repeat calls to leave state unchanged, so the operation must be safe to repeat. Alternative: rely only on a uniqueness constraint and surface errors on duplicates. This would contradict the "does nothing" edge cases, so it is rejected as the sole mechanism. A backing uniqueness guarantee may be added (see Open Questions).

2. **Favorite and unfavorite return the article as seen by the acting user.** After the state change, the response is rendered with the acting user as the current user (RULE-022). This lets the client see the new `favorited` and `favoritesCount` without a second request. Alternative: return an empty success. This is rejected because the rule requires the rendered article.

3. **Representation is computed at serialization time.** `favorited` is true when the current user is among the article's favoriting users, and false when no current user is given. `favoritesCount` is the number of favoriting users. `tagList` is the tag names. The article's own id and its author's user id are omitted (RULE-002). Computing at read time keeps one source of truth, the association. Alternative: store a denormalized counter. This is rejected because the rules give no need for it, and it adds a risk of drift.

4. **Two verbs on one resource path.** `POST` creates the favorite and `DELETE` retires it, both addressed by article slug (RULE-034). This matches the create/retire lifecycle in the rule. The legacy routes are declared before the articles resource. The target should keep an equivalent precedence so `/favorite` is never captured by a generic article route.

## Risks / Trade-offs

- [Unknown slug causes a server error in legacy] → The target should not copy this by default. Return a not-found response, pending confirmation (see Open Questions).
- [Count computed per serialization may cost extra queries on lists] → Acceptable for this scope. Batch or preload when listings are specified.
- [Concurrent duplicate favorites could race past a check-then-add] → Back the association with a uniqueness guarantee if the target allows it (see Open Questions).
- [Route ordering sensitivity] → Keep favorite routes ahead of generic article routes, or use an unambiguous path match.

## Rule Details

- RULE-002 → Article JSON representation with favorites → app/models/article.rb:32-39
- RULE-022 → Favorite and unfavorite article → app/controllers/articles_controller.rb:57-67
- RULE-029 → Favorite article idempotent → app/models/article.rb:24-26
- RULE-030 → Unfavorite article → app/models/article.rb:28-30
- RULE-034 → Article favorite and unfavorite → config/routes.rb:11-12

## Open Questions

- **Suspected defect (RULE-022, Medium confidence):** An unknown slug yields nil and then a NoMethodError, which gives a 500 instead of a not-found response. Should the target return 404? Needs a human decision.
- **RULE-022 (Medium confidence) SME question:** Is favoriting idempotent, with a unique constraint in the model? Legacy idempotency is confirmed at the operation level (RULE-029). It is unconfirmed whether the data layer also guarantees uniqueness.
- **RULE-034 (Medium confidence) SME question:** Does the controller require authentication for favorite and unfavorite? The proposal assumes an authenticated user, but this is not confirmed from the cited lines.

## Recorded decisions (implementation)

No SME answer exists; the operator's brief pre-approves keeping the legacy contract for unanswered questions.

- **0.1 unknown slug (RULE-022):** kept: 500, as legacy (the port's `NotFoundException` is mapped to 500 on the article routes).
- **0.2 authentication (RULE-034):** kept: favorite and unfavorite need a token (401 without), as legacy.
- **0.3 data-layer uniqueness:** not added. Legacy's `articles_users` has no unique index and the port's schema mirrors it; idempotency lives in the domain service (RULE-029). Task 2.3 is skipped.
