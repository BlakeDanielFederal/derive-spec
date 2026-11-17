# Design

## Context

See proposal.md (Why) for motivation. The behavior lives in the legacy `Article` model (`app/models/article.rb:24-39`). Favorites are stored as a many-to-many association between articles and users (`has_and_belongs_to_many :users`, line 10). Favorite and unfavorite are mutations on that association. The favorites count and favorited flag are computed at render time inside `as_json`, not stored.

Constraints:
- `as_json` takes the viewer as a second positional argument (`current_user`, default nil). It is not part of the standard serializer signature, so the viewer must be supplied explicitly by the caller.
- The same `as_json` output also carries `author` (the associated user) and omits `id` and `user_id`. Those fields are outside this capability, except that the omission is part of RULE-003.
- Authentication and routing are out of scope (see proposal.md - Impact). The rules assume the caller has already resolved an authenticated user.

## Goals / Non-Goals

**Goals:**
- Define favorite, unfavorite and the derived count/flag as one behavior contract that a rebuild can verify.
- Keep state changes idempotent and safe to repeat, as in the legacy behavior.
- Make the favorited flag depend on the viewer and the count depend only on the article.

**Non-Goals:**
- Reproducing the legacy persistence mechanism (join table, ORM association). Only the observable behavior is a contract.
- Defining authorization beyond "any authenticated user", for example blocking authors from favoriting their own articles.
- Caching or denormalizing the count.
- Specifying the `author` field or other article output fields.

## Decisions

**1. Treat favorites as a set of users per article.**
RULE-018 adds the user only if not already included, and RULE-019 removes the user and tolerates absence. Together they define set semantics, so repeated favorites never create duplicates and repeated unfavorites never fail. Alternative: a counter that is incremented and decremented. Rejected because the flag needs to know who favorited, and a counter cannot make the operations idempotent.

**2. Derive the count and flag at read time.**
RULE-003 computes `favoritesCount` from the number of favoriting users and `favorited` from membership of the viewer. Deriving both at read time keeps them consistent with the set in Decision 1 and avoids a second source of truth. Alternative: store a count column. Rejected because the legacy behavior has none and it adds drift risk. The trade-off is an extra count query per rendered article (see Risks).

**3. Viewer-relative flag with a safe default.**
With no current user, `favorited` is false (RULE-003 edge case). The rebuild must therefore accept an absent viewer and treat it as "not favorited", not as an error.

**4. No author restriction.**
RULE-018 states that any authenticated user may favorite, including the author. The design preserves this and adds no ownership check.

**5. Output shape belongs to the rule.**
RULE-003 also fixes `tagList` as tag names and the omission of `id` and `user_id`. The rebuild keeps these in the same output as the favorites fields so that consumers see a single article representation.

## Risks / Trade-offs

- [Read-time count adds a query per article, so list views have an N+1 cost] → The rebuild may batch or precompute the count as long as the observable value matches RULE-003.
- [Check-then-add in favorite is not atomic, so concurrent requests could create duplicates] → Enforce uniqueness of the (article, user) pair at the persistence layer in the rebuild, and keep the idempotent behavior.
- [Callers who forget to pass the viewer silently get `favorited: false`] → Make the viewer an explicit input of article rendering in the rebuild.
- [Behavior is traced to one model file; the controller wiring is not examined] → Verify the viewer is actually passed to `as_json` when the endpoints are specified.

## Rule Details

- RULE-003 → Favorites count and favorited flag → app/models/article.rb:32-39
- RULE-018 → Favorite an article idempotently → app/models/article.rb:24-26
- RULE-019 → Unfavorite an article → app/models/article.rb:28-30

## Open Questions

All three rules are High confidence. The items below are suspected defects or observations from reading the source. They need a human decision and are not stated as requirements.

- Suspected defect: `as_json(options = {}, current_user = nil)` (line 32) uses a non-standard second argument. Any call that goes through the standard JSON path (for example `render json: article` or serializing a collection) would not pass the viewer, so `favorited` would always be false. SME: do all callers pass the current user explicitly? Is the rebuild expected to reproduce this quirk or always supply the viewer?
- Suspected defect: `favorite` (line 25) is a check-then-add with no visible uniqueness constraint in this file, so concurrent requests may produce duplicate rows. SME: does the database schema enforce uniqueness on the join table?
- Observation: `favoritesCount` uses `users.count` (a database query) while `favorited` uses `users.include?`, which can load the whole association. Both are correct, but the cost differs. SME: is there a performance expectation for article lists?
- Observation: `favorite` and `unfavorite` return values (the association or collection) are unspecified here. SME: does any consumer depend on the return value, or only on the side effect?
