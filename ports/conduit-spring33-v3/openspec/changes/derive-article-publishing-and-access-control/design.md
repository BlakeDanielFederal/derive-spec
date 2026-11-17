# Design

## Context

This change records the legacy article lifecycle as a behavior contract (see proposal.md - Why). It changes no behavior. The design only fixes how the rules are captured and which ambiguities are kept out of the requirement text.

The legacy behavior is spread across four places:

- **Article controller** (`app/controllers/articles_controller.rb`): listing, slug lookup, update and delete.
- **Shared ownership helper** (`app/controllers/application_controller.rb`): `owner?`, which compares a resource's `user_id` with the current user's id.
- **Schema** (`db/schema.rb`): the `articles` table, with no NOT NULL constraints on title, slug or body, and a non-unique slug index.
- **Routes** (`config/routes.rb`): unscoped `resources` for articles, tags and comments.

Constraints that shape the approach:

- Authorization is enforced only in the controller, through `owner?`. The database enforces nothing about who owns what or what an article must contain.
- The slug is the public lookup key, but nothing guarantees it is present or unique. Lookup behavior therefore depends on data the schema does not constrain.
- Several rules are Medium confidence and have suspected defects. These are tracked in Open Questions, not written as SHALL text.

## Goals / Non-Goals

**Goals:**
- Give the rebuilt system a faithful baseline for article listing, lookup, owner-only update and delete, and the data constraints.
- Keep requirement text limited to behavior observable in the cited code.
- Keep every suspected defect and unresolved question out of the requirements and make each one visible for a human decision.

**Non-Goals:**
- Deciding whether suspected defects should be preserved or fixed in the rebuild.
- Specifying authentication, session handling, serialization or response shape. Listing renders plain records, and that is not a contract here.
- Specifying comment, tag or favorite behavior beyond how they interact with article deletion and listing filters.
- Proposing a target schema, routing layout or error-handling scheme.

## Decisions

**1. Describe the legacy behavior as it is, including failure modes.**
The rules (RULE-032, RULE-034) show that unknown slugs end in a server error rather than a not-found response. The requirements record the verified behavior (the first matching article is loaded, non-owners are refused). The failure mode is recorded as an open question. *Alternative:* writing the intended 404 as a requirement. This was rejected because it would be invented behavior with no citation, and the project rules require defects to stay out of SHALL text.

**2. Treat ownership as a single shared rule.**
Update (RULE-032) and delete (RULE-027) both depend on the same `owner?` check (RULE-030). The spec states the ownership predicate once and has the two actions refer to it. *Alternative:* restating the comparison in each action. This was rejected because it duplicates the contract and risks the copies drifting apart.

**3. Treat schema permissiveness as part of the contract.**
RULE-011 shows the database accepts null or duplicate title, slug and body. The spec records that storage-level fact only. It makes no claim that the application layer validates these fields, because the model was not part of the cited evidence. *Alternative:* assuming model-level validation exists. This was rejected as unverified and is raised as an SME question.

**4. Record listing semantics exactly as cited.**
Ordering is newest first. Paging applies only when both offset and limit are present. Filters apply for tag, author and favorited (RULE-033). The count-after-paging behavior is a suspected defect and goes to Open Questions. *Alternative:* specifying a total count independent of paging. This was rejected because it would change behavior.

**5. Record route exposure as observed.**
The unscoped routes (RULE-040) are documented as present. Whether they are intentional is left open. *Alternative:* limiting the spec to the API-scoped routes. This was rejected because the cited routes file does expose the broader set.

## Risks / Trade-offs

- [A rebuild copies defects because the spec describes them neutrally] → Open Questions flag each defect, so a human decides explicitly to preserve or fix it.
- [Duplicate or null slugs make lookup ambiguous, and "first match" depends on database ordering] → The spec states only that the first match is used. The uniqueness decision is deferred to a human.
- [Unrestricted routes expose tag and comment update and delete, which may be unintended, and use id rather than slug] → Recorded as observed. Route-surface review is flagged in Open Questions.
- [Deleting an article with comments may fail or orphan rows depending on the schema's foreign keys] → No deletion outcome for comments is specified until the SME answers.
- [Medium-confidence rules may be partly wrong] → Each is listed under Open Questions with its SME question.

## Rule Details

- RULE-011 → Articles have no required title, slug or body at the DB level → db/schema.rb:14-24
- RULE-027 → Only the owner can delete an article → app/controllers/articles_controller.rb:49-55
- RULE-030 → Resource ownership check → app/controllers/application_controller.rb:20-22
- RULE-032 → Only the owner can update an article → app/controllers/articles_controller.rb:37-47
- RULE-033 → Article listing, newest first, with filters → app/controllers/articles_controller.rb:4-13
- RULE-034 → Article lookup by slug → app/controllers/articles_controller.rb:71-73
- RULE-040 → Unscoped duplicate resource routes → config/routes.rb:2-4

## Open Questions

- **RULE-011 (Medium, suspected defect):** The slug is the route identifier but has no unique constraint, and title, slug and body may be null. Does the Article model guarantee slug uniqueness and presence?
- **RULE-027 (Medium, suspected defect):** `has_many :comments` has no dependent option. Comments may block deletion through a foreign key in some schemas, or be orphaned. What should happen to comments when an article is deleted?
- **RULE-032 (Medium, suspected defect):** Update passes `article_params`, which includes `tagList`, directly to the update call. This likely raises an unknown-attribute error when `tagList` is sent. An unknown slug gives a nil article and a server error rather than a 404. Should `tagList` be handled separately, and should unknown slugs return 404? The rule was demoted from P0 by the panel, and the authorization behavior itself was re-derived and confirmed.
- **RULE-033 (Medium, suspected defect):** `articlesCount` is computed after offset and limit are applied, so it is not the total. Should it count all matching articles across pages? The tag filter scope is misspelled `fitler_by_tag` consistently in both places, so it works, but it should be confirmed as harmless to preserve.
- **RULE-034 (Medium, suspected defect):** Despite the bang name, `set_article!` has no not-found handling, so an unknown slug leaves the article nil and causes a NoMethodError (500). Should unknown slugs return 404?
- **RULE-040 (Medium, suspected defect):** The top-level `resources` routes have no `only:` restriction and expose update and destroy for tags and comments, keyed by id rather than slug. Are these routes intentional or leftover scaffolding?
