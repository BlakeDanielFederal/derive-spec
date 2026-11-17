# Design

## Context

See proposal.md (Why) for motivation. Two legacy behaviors shape this design:

- `TagsController` serves the list of all tag names and skips the `authorize_request` filter (`app/controllers/tags_controller.rb:2-6`). Every other controller in the legacy app is presumed to enforce that filter. This one is deliberately exempt.
- The `articles_tags` join table in `db/schema.rb:26-30` was declared with an index whose column expression is quoted (`":article_id,"`, `":tag_id"`). The index therefore does not cover `article_id` or `tag_id`, and nothing prevents duplicate article-tag pairs.

The spec for `content/tags` records only this observed behavior. Whether to keep or fix the index is a design question, handled under Decisions and Open Questions.

## Goals / Non-Goals

**Goals:**
- Make the public, unauthenticated readability of the tag-name list an explicit contract (RULE-042).
- State the integrity guarantees the article-tag association actually gives, which are none for uniqueness and none for lookup (RULE-046).
- Keep the observed behavior and the suspected defect separate: behavior goes in the spec, and the decision about the defect goes in this document.

**Non-Goals:**
- Designing authentication or authorization mechanics, routing, or serialization of the tag list.
- Designing tag or article creation and editing, or any UI presentation of tags.
- Choosing migration tooling.
- Adding tag-based filtering, ordering, or pagination. The legacy rule says only that all tag names are returned.

## Decisions

### D1: The tag list stays readable without credentials
RULE-042 requires that any request to the tag list succeeds without authorization. The spec states this as a requirement.
- **Why:** Consumers that display or filter by tags depend on reading tags before any user signs in (see proposal.md, Impact).
- **Alternative considered:** Require authentication on the tag list. This was rejected because it contradicts the observed contract and would break anonymous clients.
- **Consequence:** The tag list is an explicit, documented exemption from the general authorization rule, not an omission.

### D2: The spec describes the association's integrity gap as observed behavior
RULE-046 is written as "no effective index or uniqueness constraint on article or tag". It is not written as a desired property.
- **Why:** The project rule is that requirements describe verified legacy behavior and that suspected defects live in design.md. Stating "duplicates are prevented" would be false against the source. Stating "duplicates must be allowed" would turn a probable accident into a mandate.
- **Alternative considered:** Specify the corrected behavior (a unique composite index on the pair). This was rejected for the spec because it is not what the legacy system does. It remains a candidate for the rebuild, to be settled in Open Questions.

### D3: The preserve-or-correct decision for the rebuilt association is deferred to a human
This design does not choose between reproducing the malformed index and adding a correct index or uniqueness constraint. That choice affects data handling, because existing data may already contain duplicate pairs, and it affects the task breakdown. It is raised as an open question instead of being decided silently.

## Risks / Trade-offs

- [Tag list is public, so tag names are exposed to anyone] → Accepted by RULE-042. Tag names are taxonomy labels, not user data. Confirm that no private or internal tags exist.
- [Duplicate article-tag pairs may exist in legacy data] → Any data migration must count and handle duplicates before a uniqueness constraint is introduced. Otherwise the constraint fails to apply.
- [Lookups by `article_id` or `tag_id` get no index support] → Performance degrades as the table grows. A correct index would fix this, subject to the open question below.
- [Duplicate pairs could surface in downstream results, for example repeated tags on an article] → Consumers should not assume uniqueness until a constraint exists.
- [Spec describes a defect-shaped behavior] → The spec is worded as observed behavior only, and the defect is tracked here so it is not copied forward unnoticed.

## Rule Details

- RULE-042 → Tag list is public → app/controllers/tags_controller.rb:2-6
- RULE-046 → Article-tag association has a malformed index → db/schema.rb:26-30

## Open Questions

- **Suspected defect (RULE-046):** The `articles_tags` index was created with a quoted expression (`":article_id,"`, `":tag_id"`), so it is effectively useless and duplicate article-tag pairs are not prevented. Should the rebuild (a) preserve the behavior, (b) add a correct non-unique index for lookup only, or (c) add a unique composite index on (article_id, tag_id)? If (c), how should existing duplicate rows be deduplicated first? Confidence in the observation is High. The intent behind it is unknown.
- **Public exposure (RULE-042):** Confidence is High. Confirm for the record that skipping `authorize_request` was intentional and not an oversight. If it was intentional, no change is needed.
