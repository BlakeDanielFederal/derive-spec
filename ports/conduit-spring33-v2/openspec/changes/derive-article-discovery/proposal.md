# Proposal

## Why

The rebuilt system needs a clearly specified contract for how readers find articles: the public listing with filters and paging, the personalized feed, the tag listing, and slug-based addressing. The legacy behavior is only implicit in controller and routing code, and several of its details look defective or ambiguous, such as feed direction, the paging count and the tag filter name. Capturing it as a spec now lets the rebuild keep the verified behavior and resolve the open questions on purpose.

## What Changes

- Add an article listing behavior (RULE-045, RULE-058):
  - Articles are returned newest first.
  - Readers can filter by tag, author and favorited user. Each filter is an exact match on the tag name or username and is applied only when a value is supplied.
  - Paging applies only when both offset and limit are supplied. If only one is given, paging is ignored and all articles are returned. There is no default limit.
  - The response contains the articles and an article count. In the legacy behavior the count reflects the paged result, not the total.
- Add a personalized feed behavior (RULE-044):
  - An authenticated user receives articles from the users related to them through the follow relationship, newest first.
  - Paging is not applied to the feed.
  - The direction of the follow relationship is unconfirmed (open question for design).
- Add a tag listing behavior (RULE-060): clients can retrieve the list of tags, and this is the only tag operation exposed under the versioned API.
- Add article addressing behavior (RULE-051, RULE-052):
  - Under the versioned API, articles are addressed by slug.
  - Comments nested under an article support list, create and delete only.
  - The feed is a collection-level address that does not conflict with slug addressing.
  - The legacy system also exposes unrestricted root-level article, tag and comment addresses keyed by id. These look like leftovers and are recorded as an open question, not as required behavior.

Open questions and suspected defects stay in design.md, not in requirement text. They cover the tag filter name, whether listing requires authentication, whether the count should be the total, the feed direction, and the root-level routes.

**Out of scope:** authentication and session mechanics, user and follow model internals, article create/update/delete, comment content rules, favoriting mechanics, serialization format details, and infrastructure and UI chrome.

## Capabilities

### New Capabilities
- `content/article-discovery`: How articles are found. Covers the filtered and paged public listing, the followed-users feed, the tag listing, and slug-based article addressing with nested comments (RULE-044, RULE-045, RULE-051, RULE-052, RULE-058, RULE-060).

### Modified Capabilities

None.

## Impact

- **Specs:** adds `specs/content/article-discovery/spec.md`.
- **Legacy sources referenced:** the articles controller (listing and feed), the article model filter scopes, and the route definitions.
- **APIs:** the article list, article feed and tag list endpoints, plus slug-keyed article and comment addresses under the versioned API.
- **Dependencies:** relies on user, follow and favorite relationships, which are specified elsewhere.
- **Risk:** the feed direction, tag filter naming, count semantics, listing authentication and root-level route exposure are unresolved. The design phase must settle them before implementation.
