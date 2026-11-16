# Design

## Context

This change specifies the `content/article-authoring` capability. See proposal.md (Why, What Changes) for motivation and scope. The legacy system is a Rails application. Article behavior is split across three places:

- `ArticlesController` handles create, update, destroy and slug lookup.
- The `Article` model derives the slug and synchronizes tags.
- `ApplicationController` provides the ownership helper.

The schema (`db/schema.rb`) has no status fields. It declares timestamps as NOT NULL. The slug column has only a non-unique index. Title, slug, description and body are all nullable.

Constraints from the legacy code that shape the approach:

- Authorization is a per-action ownership comparison, not a policy layer.
- Slug and tag behavior live in model callbacks and methods, so they run on every save.
- Several behaviors are defects or ambiguities (see Open Questions). The specs must not encode them as intended behavior.

## Goals / Non-Goals

**Goals:**
- Give each rule one place in the capability, so the author-only, slug, tag and lifecycle behaviors are specified once.
- Keep requirement text limited to behavior the legacy code demonstrably has. Defects and unresolved questions stay in this document.
- Make each rebuilt behavior traceable to a legacy citation (see Rule Details).

**Non-Goals:**
- Redesigning authentication, sessions, routing or serialization.
- Specifying comment or favorite cleanup on article delete, feeds, listing or filtering.
- Choosing the fix for any open defect. That needs a human decision first.

## Decisions

**1. One capability for the whole article lifecycle.** Create, edit, delete and lookup share the same ownership check, slug rule and tag handling. Splitting them would repeat those rules across specs. Alternative: separate capabilities per operation. Rejected because the rules cross operations (RULE-001, RULE-049, RULE-030).

**2. Ownership is one shared check.** RULE-049 defines ownership as the article's user reference equalling the current user's id. RULE-005 (edit) and RULE-023 (delete) both depend on it. The design keeps it as a single reusable predicate, because two P0 rules depend on it and divergent copies would be a security risk. Alternative: inline comparisons per action. Rejected for that reason.

**3. Hard delete with no lifecycle states.** RULE-043 shows the schema has no draft, published or soft-delete field, and RULE-023 destroys the record. The spec therefore describes permanent deletion and does not invent states. Alternative: add soft delete. Rejected as new behavior beyond the legacy contract.

**4. Slug derived from the title on every save.** RULE-001 forces this: the slug is recomputed on create and update. The spec records the observable behavior (lowercase, URL-safe, hyphen-separated). The consequences for rename, empty titles and collisions are open questions, not requirements.

**5. Tag handling stays find-or-create and append on create.** RULE-025 and RULE-030 describe tags being found or created by name and attached. The spec captures only that. Replacement on edit and duplicate prevention are not specified because they are unresolved (see Open Questions).

**6. Timestamps always recorded.** RULE-044 requires created and updated times on articles. The spec states this as a persistence guarantee. It does not cover other tables beyond the article's own.

**7. Defects are kept out of SHALL text.** RULE-005 (401 vs 403 and tag handling), RULE-013 (unknown slug yields a server error) and RULE-067 (non-unique slug) describe suspected defects. The specs state only the confirmed core: non-owners are refused and ownership is checked. The error and uniqueness behavior waits for a decision.

## Risks / Trade-offs

- [Slug changes on rename break old links] → Decide on slug stability before the rebuild ships. Until then, document the behavior as observed.
- [Duplicate or empty slugs make lookup ambiguous or unreachable] → Decide on a uniqueness and non-empty policy. Until then, do not promise that a slug identifies exactly one article.
- [Unknown slug returns a server error] → Treating it as a not-found response is the likely intent. This changes observable behavior, so it needs approval.
- [Edit ignores or mishandles tags] → The spec makes no promise about tag changes on edit. Callers must not depend on it.
- [Append-only tag sync can attach duplicates and never removes tags] → Specify only the find-or-create and attach behavior.
- [Slug rule priority is disputed] → The panel demoted it from P0. Keep it at P1 pending SME confirmation.
- [Preserving legacy quirks reproduces defects] → Accepted for now, because the contract is fidelity first. Fixes are decided deliberately through the open questions.

## Rule Details

- RULE-001 → Slug derived from title on every save → app/models/article.rb:43-45
- RULE-005 → Only the author may edit an article → app/controllers/articles_controller.rb:37-47
- RULE-013 → Article lookup by slug without not-found handling → app/controllers/articles_controller.rb:71-73
- RULE-023 → Only the author may delete an article → app/controllers/articles_controller.rb:49-55
- RULE-025 → Article creation with tag sync → app/controllers/articles_controller.rb:25-35
- RULE-030 → Tag sync by name with find-or-create → app/models/article.rb:16-22
- RULE-043 → Schema defines no state or status fields → db/schema.rb:13-77
- RULE-044 → Record timestamps → db/schema.rb:20-69
- RULE-049 → Owner check helper → app/controllers/application_controller.rb:20-22
- RULE-067 → Article slug lookup (non-unique) → db/migrate/20230104113934_create_articles.rb:13-13

## Open Questions

- **RULE-001 (Medium), slug stability.** The slug is recomputed on every save, so a title edit breaks old links. Should the slug stay fixed after creation? A symbols-only title can produce an empty slug, and nothing guarantees uniqueness or non-emptiness. SME: confirm the priority. The panel demoted it from P0 because it is URL behavior with no compliance or financial impact.
- **RULE-005 (Medium), tags on edit.** Update passes `tagList` to the model update and never calls tag sync. This may raise an unknown attribute error or silently ignore tag changes. Should edit change tags? The panel also questioned fidelity of the rule text.
- **RULE-005 (Medium), status code.** A non-owner receives 401, not 403. Which should the rebuilt system return?
- **RULE-013 (High), suspected defect.** Lookup uses a non-bang find despite the `!` name. An unknown slug leaves the article nil and causes a NoMethodError (500). Should it be a 404?
- **RULE-030 (Medium), tag replacement and duplicates.** Sync only appends and never removes tags. Repeating it with the same names can attach duplicate join rows because there is no include? guard. Tag has no name validation. Should updating replace the tag set, and should duplicates be prevented?
- **RULE-067 (Medium), slug uniqueness.** The slug index is not unique, and title, slug, description and body are nullable. Is uniqueness enforced in application code? What happens when two articles share a title, and which article does lookup return?
- **RULE-025 (High), priority.** The panel demoted this from P0 because it is core CRUD with functional tag syncing. Confirm the priority with an SME. A missing `:article` key raises ParameterMissing. Is that response acceptable?
- **RULE-044 (Medium), citation.** The citation was re-corrected after an earlier wrong one. Confirm the timestamp behavior at db/schema.rb:20-69.
