# Proposal

## Why

Article favoriting is a core engagement feature, but its behavior (favoriting, unfavoriting, and the derived favorites count and per-viewer favorited flag) is not yet captured as a behavior contract in the rebuilt system. Specifying it now gives the rebuild a verifiable, traceable definition of this feature, derived from the legacy source.

## What Changes

- Introduce the article favorites behavior as a single capability covering both state changes and the derived read values.
- Favoriting: an authenticated user can favorite an article. Repeating the action does not create duplicates. Any authenticated user may favorite, including the article's author (RULE-018).
- Unfavoriting: an authenticated user can remove their favorite. Unfavoriting an article that was never favorited is harmless and causes no error (RULE-019).
- Derived values on article output: each article reports its favorites count (the number of users who favorited it) and a favorited flag that is true only when the current viewer has favorited it. With no current user, the flag is false (RULE-003).
- Article output also lists tag names as a tag list and omits internal identifier fields (id and user_id) (RULE-003).
- No breaking changes.

## Capabilities

### New Capabilities
- `content/favorites`: Favoriting and unfavoriting of articles by users, plus the derived favorites count and per-viewer favorited flag shown on an article (RULE-003, RULE-018, RULE-019).

### Modified Capabilities

(none)

## Impact

- **Behavior affected**: article favoriting state changes and the favorites-related fields in article output.
- **Source traced**: legacy article model, lines 24-39 (`app/models/article.rb`).
- **Out of scope**: routing and HTTP endpoint plumbing, authentication mechanics, persistence and infrastructure, UI presentation, and article creation, editing or listing behavior beyond the favorites-related fields above.
- **Notes**: suspected defects and open questions are recorded in design.md, not in the specs.
