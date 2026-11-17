# Design

## Context

This change documents the read side of article discovery in the legacy Rails app: the article listing, the followed-authors feed, the tag listing, and the article JSON representation. See proposal.md - Why for motivation.

The legacy behavior is spread across three places:

- `ArticlesController` handles listing (`index`) and the feed (`feed`).
- The `Article` model holds the filter scopes and the `as_json` serialization.
- `TagsController#index` returns tag names.

The target must follow the legacy behavior as a contract. Several rules carry suspected defects. The specs record observable legacy behavior, and every unresolved question is kept in Open Questions, not in requirement text.

This capability depends on things other capabilities own: the current-user identity, the follow and favorite relationships, and tag data.

## Goals / Non-Goals

**Goals:**
- Make the listing, filtering, paging, feed, tag listing and article representation behavior explicit and testable.
- Keep the legacy semantics that clients can observe, including page-based `articlesCount` and unbounded results when paging is not given.
- Keep unconfirmed points visible, so they are settled by a person and not by guesswork during the rebuild.

**Non-Goals:**
- Fixing suspected defects (count semantics, default page limit, feed direction, author email exposure) before a person confirms the intended behavior.
- Changing how articles, favorites, follows or tags are created or stored.
- Specifying UI presentation, routing or authentication.

## Decisions

**1. Treat the legacy behavior as the contract, and record defects separately.**
The rules are derived from existing code, and consumers may depend on what it does today. The specs therefore state observed behavior. Suspected defects go to Open Questions. Alternative: correct the defects in the new spec. This was rejected because the intended behavior is unconfirmed, and several rules (RULE-050 at Low confidence, RULE-051, RULE-055, RULE-002 at Medium) cannot be settled from code alone.

**2. Paging applies only when both offset and limit are present.**
RULE-051 shows paging is conditional, with no default or maximum. The design keeps that. Alternative: add a default limit. This was rejected for now because it would change the observable contract for clients that rely on getting everything. It is raised as an open question.

**3. Filters are exact-match scopes on tag name, author username and favoriter username.**
RULE-055 defines them as exact matches. Case sensitivity depends on the database collation, so the design says matching is exact and does not promise case-insensitive behavior. Alternative: normalize case. This was rejected because it would widen results beyond the legacy contract.

**4. Treat the tag filter by its behavior, not by its misspelled name.**
The legacy scope name `fitler_by_tag` is a typo. The spec describes the filter's behavior (articles whose tags match the given name) and does not fix any method name. The naming is an implementation matter and is left to the rebuild. Whether the typo is a latent bug in the legacy code is an open question.

**5. The feed is defined by the relationship the legacy code reads, with direction unconfirmed.**
RULE-050 reads the current user's `followers` and returns articles by those users, without paging. The spec describes the feed as articles by users related to the current user through that relationship. It does not claim which direction the legacy code reads. Alternative: assume the intended meaning, which is the users the current user follows. This was rejected because confidence is Low and a wrong assumption would silently change who appears in the feed.

**6. The article representation is a fixed shape computed per viewer.**
RULE-002 omits `id` and `user_id` and adds `author`, `favorited`, `favoritesCount` and `tagList`. `favorited` depends on the viewing user and is false when nobody is signed in. Alternative: expose ids for client convenience. This was rejected because it breaks the legacy shape.

**7. The tag listing is unfiltered.**
RULE-069 (High confidence) returns the names of all tags for any request. No pagination or authentication is added.

## Risks / Trade-offs

- [`articlesCount` reflects the page, not the total, so clients may mis-paginate] → Record it as legacy behavior and ask the owner whether it should change.
- [Unbounded listing and feed can return very large responses] → Keep the legacy behavior in the spec and flag a default limit as an open question. Consider operational limits at the infrastructure layer.
- [Paging is applied before filters in the legacy code, so a page may hold fewer matches than requested] → Document the observed ordering and confirm intent before changing it.
- [The feed may be inverted, showing the wrong users' articles] → Do not assert the direction in the spec. Resolve it with the owner before implementation.
- [The author object exposes the author's email to every reader] → Record it as legacy behavior and confirm intent. If it is unintended, this is a privacy issue to fix before release.
- [Filter matching depends on database collation, so behavior may differ across databases] → State that matching is exact and verify collation in the target.

## Rule Details

- RULE-002 → Article representation with favorites and tags → app/models/article.rb:32-39
- RULE-050 → Feed of followed users' articles → app/controllers/articles_controller.rb:15-19
- RULE-051 → Article listing newest first with optional filters → app/controllers/articles_controller.rb:4-13
- RULE-055 → Article filters by tag, author, favoriter → app/models/article.rb:12-14
- RULE-069 → Tag listing → app/controllers/tags_controller.rb:4-6

## Open Questions

- RULE-002 (Medium): Is it intended that an article's author email is returned to every reader? The author comes from `User#as_json`, which exposes the email. The author's `following` flag is also not included. Is that intended?
- RULE-050 (Low): Does `User#followers` hold the people the user follows or the people following the user? The feed may be inverted, or the model may name the relationship inversely. The feed is also not paged. Is that intended?
- RULE-051 (Medium): Should `articlesCount` be the total matching count, not the count of the page? Should a default page limit exist? Paging is applied before filters and results are unbounded when limit is omitted. Is that intended?
- RULE-051 (Medium): The controller calls `fitler_by_tag`, a typo. Does the model define the same spelling, so that the call works, or does the tag filter fail?
- RULE-055 (Medium): Is `fitler_by_tag` called under that spelling anywhere, or is the typo a latent bug? Callers that use `filter_by_tag` would fail. Is case-sensitive matching, which depends on database collation, intended?
