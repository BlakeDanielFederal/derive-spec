# Proposal

## Why

Readers need a dependable way to find and view articles: browsing a listing, narrowing it by tag, author or favoriter, following a personal feed, discovering tags, and seeing each article with its author, favorite and tag information. These behaviors exist in the legacy system but are undocumented and carry suspected defects (unclear feed semantics, page-based counts, unbounded results). The rebuilt system needs them captured as explicit behavior contracts first.

## What Changes

- Define article listing, newest first, with optional filtering by tag, author and favoriter. Filters use exact matching on the tag name or username. Optional offset and limit paging applies only when both are supplied; otherwise all matching articles are returned, with no default or maximum page size (RULE-051, RULE-055).
- Define the reported article total (`articlesCount`) as taken from the paged result rather than the total matching set. This is recorded as legacy behavior, and whether it should change is an open question (RULE-051).
- Define a personalized feed for an authenticated user, made up of articles by the users related to them through the follow relationship, with no paging. Which direction of the relationship the legacy system uses is unconfirmed (RULE-050).
- Define the article representation: it omits internal identifiers, includes the author, whether the viewing user has favorited the article (false when nobody is signed in), the favorites count, and the list of tag names (RULE-002).
- Define a tag listing that returns the names of all tags for any request (RULE-069).
- Open questions are kept out of the requirements and go to design.md. They cover the typo in the tag filter name, the feed direction, the count semantics, the lack of a default page limit, and the author email being exposed to every reader.
- No breaking changes. This is a new capability derived from legacy behavior.

## Capabilities

### New Capabilities
- `content/article-discovery`: Article listing with filters and paging, followed-authors feed, tag listing, and article presentation with author, favorite state and tags (RULE-002, RULE-050, RULE-051, RULE-055, RULE-069).

### Modified Capabilities
<!-- None: no existing specs have their requirements changed. -->

## Impact

- **Legacy code covered**: the article model's serialization and filter scopes (`app/models/article.rb:12-14`, `app/models/article.rb:32-39`), the article listing and feed (`app/controllers/articles_controller.rb:4-19`), and the tag listing (`app/controllers/tags_controller.rb:4-6`).
- **Consumers**: the read-only API clients that browse, filter and view articles and tags.
- **Out of scope**: creating, editing and deleting articles; favoriting and following actions; comments; authentication and session handling; user profile representation beyond what appears in an article; routing, persistence and other infrastructure; and UI presentation.
- **Dependencies**: relies on the identity of the current user, on the follow and favorite relationships, and on tag data, all owned by other capabilities.
