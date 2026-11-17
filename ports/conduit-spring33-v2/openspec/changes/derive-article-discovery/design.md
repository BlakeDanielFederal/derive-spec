# Design

## Context

This design covers the `content/article-discovery` capability. See proposal.md - Why for motivation. The legacy behavior is implicit in three places: the articles controller (listing and feed), the Article model filter scopes, and the route definitions. The listing and feed are controller actions that build a relation from the Article model and return it. Addressing is set by two overlapping route groups: a root-level group keyed by id, and a versioned `/api` group keyed by slug.

Constraints that shape the approach:
- Requirements are behavior contracts traced to legacy citations. Suspected defects and low-confidence points are recorded here, not written into SHALL text.
- Follow, favorite and user models are specified elsewhere. This design relies on them but does not define them.
- The legacy feed direction is unconfirmed (see Open Questions). The Rails API contract is kept as the baseline until a person decides otherwise.

## Goals / Non-Goals

**Goals:**
- Preserve the verified legacy discovery behavior: newest-first ordering, optional exact-match filters, both-or-neither paging, the `{articles, articlesCount}` response shape, the feed, the tag listing and slug addressing.
- Make each unresolved legacy quirk an explicit, traceable decision or open question, not an accidental carry-over.
- Keep requirement text free of defect speculation.

**Non-Goals:**
- Authentication and session mechanics, follow and user model internals, article create/update/delete, comment content rules, favoriting mechanics and serialization details.
- Fixing legacy defects silently. Any behavior change needs a decision from a person first.
- Redesigning pagination, for example adding a default limit or cursor paging.

## Decisions

**D1. Keep the listing as one ordered relation with optional, independent filters.**
RULE-045 and RULE-058 force this. Each of the tag, author and favorited filters applies only when its value is present, and each is an exact match on tag name or username. Filters compose by narrowing the same relation. The alternative was a separate search endpoint per filter. It was rejected because the legacy contract exposes a single listing and the rules describe one.

**D2. Apply paging only when both offset and limit are present.**
RULE-045 states this and its edge case confirms it. If only one value is given, paging is ignored and all articles are returned. There is no default limit. We keep this because changing it alters the observable contract. The alternative was to default the missing value. It would be friendlier, but it would be a new behavior the legacy source does not support, so it is left as a possible later change.

**D3. Report `articlesCount` as the count of the returned (paged) relation.**
RULE-045 records that the count is computed after offset and limit. We keep this as the baseline to match the legacy contract. A total count is the more usual pagination meaning. Switching to it is a spec-affecting choice and is listed in Open Questions, not decided here.

**D4. Keep the feed as an unpaged, newest-first collection with a single follow-relationship lookup.**
RULE-044 forces unpaged output and created_at descending order. The feed route is a collection route under `/api/articles`, so it is matched before `:slug` and does not collide with it (RULE-051). The alternative was to reuse the listing with a "followed" filter. It was rejected because the feed ignores paging and filters in the legacy behavior.

**D5. Keep the feed relationship direction as the legacy Rails behavior, flagged spec-affecting.**
RULE-044 selects articles whose author is in the current user's `followers` association. That may be the reverse of the intended "people I follow". The direction depends on the user model, which is out of scope, and a person has marked it not-sure. We therefore keep the legacy association as the baseline and do not assert the direction in requirement text beyond what the rule states. The decision must be settled before implementation because it changes who appears in the feed.

**D6. Use slug addressing for articles and nested comments under the versioned API.**
RULE-051 forces slug as the article parameter. Comments support list, create and delete only. They have no update and no individual show. The alternative was id addressing, which the root-level routes already provide. It was rejected for the versioned API because the contract is slug-keyed.

**D7. Expose the tag listing as index only under the versioned API.**
RULE-060 limits the versioned API to `GET /api/tags`. No tag create, update or delete is exposed there.

**D8. Do not carry the root-level unrestricted routes into required behavior.**
RULE-052 documents full REST exposure for comments, tags and articles at root level, keyed by id. These look like scaffold leftovers and duplicate the `/api` routes. The proposal already treats them as an open question, so the spec does not require them. If a person confirms they are intentional, the spec gains a requirement.

**D9. Treat the tag filter name as an internal detail.**
RULE-058 notes the scope is spelled `fitler_by_tag`, and RULE-045 calls it by that name. The observable contract is "filter by exact tag name". The spelling is an implementation detail and is not part of the behavior contract. The rebuild uses a correctly spelled name. Whether the legacy tag filter actually works is an open question.

## Risks / Trade-offs

- [Feed direction may be wrong] → Keep the legacy association as baseline, flag it spec-affecting, and require a decision before implementation.
- [Count reflects the paged result, so clients cannot compute total pages] → Document it as legacy behavior and leave a total count as an explicit decision.
- [Paging silently ignored when only one of offset or limit is given, which can return a very large unbounded result] → Keep the legacy contract and note the risk. Consider a default limit only after a person approves it.
- [Tag filter may have failed in legacy with a missing-method error] → Behavior is specified as exact tag-name match, and the open question confirms intent.
- [Listing may have required authentication unintentionally] → Authentication is out of scope here and is raised as an open question.
- [Unrestricted root-level routes expose create, update and delete for tags and comments] → Excluded from required behavior and flagged for removal review.
- [Dependence on follow and favorite models specified elsewhere] → Reference those specs and keep this capability to discovery behavior only.

## Rule Details

- RULE-044 → Feed of followed users' articles → app/controllers/articles_controller.rb:15-19
- RULE-045 → Public article listing with filters and pagination → app/controllers/articles_controller.rb:4-13
- RULE-051 → Slug-keyed articles with nested comments and feed → config/routes.rb:14-17
- RULE-052 → Public unscoped CRUD exposure for comments, tags, articles → config/routes.rb:2-4
- RULE-058 → Article filter scopes → app/models/article.rb:12-14
- RULE-060 → Tag listing → config/routes.rb:25-25

## Open Questions

- **[SPEC-AFFECTING] RULE-044 (confidence Low): feed direction.** Legacy: the feed lists articles whose author FOLLOWS the current user (`@current_user.followers`), not articles by users the current user follows. The Rails API contract is kept as baseline. SME question: does `User#followers` return the users I follow or the users who follow me? The feed should show articles from the people I follow. Suspected defect: the association may be in the wrong direction. The answer changes the feed requirement.
- **RULE-045 (confidence Medium): tag filter name.** Line 8 calls `fitler_by_tag`. Does Article define the misspelled `fitler_by_tag`, or `filter_by_tag`? If they do not match, tag filtering raises NoMethodError in legacy. Suspected defect.
- **RULE-045 (Medium): listing authentication.** The endpoint requires authentication because the before_action is not skipped. Should article listing be public? Suspected defect.
- **RULE-045 (Medium): `articlesCount` semantics.** The count is for the paged relation, not the total. Should it be the total before paging? Suspected defect.
- **RULE-052 (Medium): root-level routes.** Are the root-level `/comments`, `/tags` and `/articles` routes intentionally public, or scaffold leftovers to remove? They expose destroy, update and create for tags and comments without the `/api` prefix. Suspected defect.
- **RULE-058 (High) note:** the `fitler_by_tag` misspelling is a suspected defect. Callers must use the misspelled name in legacy. The rebuild spelling is decided in D9.

## Recorded decisions (implementation)

No SME answer exists for the open questions; the operator's brief pre-approves keeping the legacy contract for every unanswered question, and the RULE-044 disposition is `not-sure` with "Rails API contract kept".

- **RULE-044 feed direction:** kept as legacy. The feed lists articles whose author FOLLOWS the current user (a `followers` row with `follower_id` = author, `following_id` = current user). Spec text and test-plan rows already state "related through the follow relationship"; no change needed.
- **RULE-045 (a) listing authentication:** kept. GET /api/articles needs a token (401 without), as legacy.
- **RULE-045 (b) `articlesCount`:** kept. It is the number of articles returned, after paging.
- **RULE-045 (c) tag filter:** it works in legacy (the scope and its caller share the misspelling `fitler_by_tag`); the port filters by exact tag name (D9).
- **RULE-052 root-level routes:** kept as legacy observes them: GET /tags (public), GET and POST /articles (same as /api/articles), GET/PUT/PATCH/DELETE /articles/:id (no slug there, so no article: 500, 401 without a token), GET/POST /comments and DELETE /comments/:id (no article: 404, 401 without a token). Legacy's other root actions do not exist and answer 404, as the port does.
- **Odd paging values (not in the spec):** legacy parses offset/limit with Ruby's `to_i` (offset `abc` = 0, `2abc` = 2) and passes negatives to SQLite. The port does not reproduce Ruby number parsing: offset and limit, when given, must be non-negative integers, else 400. A blank value counts as absent, as in legacy.
- **Duplicates (not in the spec):** legacy lists an article once per matching join row when no author filter is given (an article tagged `["x","x"]` appears twice under `?tag=x`), and with both author and favorited it applies both usernames to the author (ActiveRecord table aliasing). These are ActiveRecord SQL side effects (architecture s.1); the port lists each matching article once, with the filters ANDed on their own meaning.
- **`favorited` in lists:** legacy renders lists without a current user, so `favorited` is always false in the list and the feed; the port keeps that.
