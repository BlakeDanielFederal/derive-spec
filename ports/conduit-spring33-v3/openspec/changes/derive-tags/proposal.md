# Proposal

## Why

The legacy system exposes a tag taxonomy: a public list of tag names and an association between articles and tags. This behavior has no spec in the rebuilt system. The rebuild needs a verified contract for who may read tags and what guarantees the article-tag association gives, including the gaps in those guarantees.

## What Changes

- Specify that the list of all tag names can be read by anyone. No authentication or authorization is required (RULE-042).
- Specify that the article-tag association gives no effective uniqueness or lookup guarantee on article or tag. The legacy index definition is malformed, so duplicate article-tag pairs are not prevented (RULE-046).
- Record RULE-046 as a suspected defect in the legacy system. The spec describes only the observed behavior. Whether to preserve or correct it is an open question for design.md, not a requirement.

## Capabilities

### New Capabilities
- `content/tags`: Public listing of tag names (RULE-042) and the article-tag association's integrity characteristics (RULE-046).

### Modified Capabilities

None.

## Impact

- **Behavior contract:** adds one new spec, `content/tags`, with delta requirements for RULE-042 and RULE-046.
- **Consumers:** any client that shows or filters by tags depends on the tag list being readable without credentials.
- **Data:** the article-tag association may contain duplicate pairs and has no effective index. Any migration or rebuild must decide how to handle this, and design.md will cover that decision.
- **Out of scope:** authentication mechanics, request routing, database and migration tooling, serialization format, UI presentation of tags, and the creation or editing of tags and articles.
