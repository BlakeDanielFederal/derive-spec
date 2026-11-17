# Design

## Context

The only source for this capability is the Rails route definitions in `config/routes.rb:2-23`, declared inside `Rails.application.routes.draw`. The file holds two route groups: a short block of unprefixed resources (lines 2-4) and an `/api` block that names specific controller actions (lines 5-23). See proposal.md - Why for motivation.

Constraints that shape the approach:

- The route file only declares which method and path pairs reach which controller action. It enforces no authentication or authorization. Those controls would live in the controllers, which this change did not read.
- Articles are identified by `:slug` under `/api` and by the default identifier on the unprefixed route. Profiles are identified by `:username`. Users are limited to show and create.
- Unmatched requests fall through to the framework's default routing error (404). The route file declares no custom handler for them.

## Goals / Non-Goals

**Goals:**

- Record the route surface as a behavior contract that a rebuild can compare against route by route.
- Keep the `/api` surface and the unprefixed duplicate surface distinct in the specs, so the rebuild can decide on each separately.
- Keep suspected defects and unconfirmed intent out of requirement text and in Open Questions.

**Non-Goals:**

- Specifying authentication or authorization behavior. Controller-level rules own that.
- Specifying controller behavior, request or response payloads, or framework and server configuration.
- Deciding whether the unprefixed routes should be carried forward. This design records them and does not decide.

## Decisions

**D1. Describe the unprefixed routes as observed behavior, without judging them (RULE-065).**
The specs state that the standard seven actions are routed, including create, update and destroy for tags and comments. The "leftover generator output" reading is a suspicion with Medium confidence, so it stays in Open Questions. *Alternative:* mark the routes as deprecated or defective in the specs. Rejected because the source cannot show intent, and spec text should only state what the code does.

**D2. Treat the two article identifier schemes as separate contracts (RULE-065, RULE-066).**
The unprefixed route uses the default identifier and the `/api` route uses `:slug`. The specs name each scheme where it applies and do not merge them. *Alternative:* a single "articles" requirement. Rejected because it would hide the difference that matters most to a rebuild.

**D3. State that the route map enforces no access control (RULE-066).**
The `/api` requirements say only that a matching request is dispatched to the named action. Any statement about who may call an endpoint belongs to controller-level rules. *Alternative:* infer protection from endpoint names such as `current` or `feed`. Rejected because names do not prove enforcement.

**D4. Capture unmatched-route handling as a fall-through to the framework default (RULE-066).**
No explicit catch-all route is declared. The specs describe the 404 as default behavior and do not specify a custom error format.

**D5. Keep both rules in one capability, `platform/api-routing`.**
Both rules derive from one file and describe one route table. Splitting them would separate surfaces that a rebuild has to reconcile together.

## Risks / Trade-offs

- [Unprefixed write routes may be reachable without intended controls] → Record them as observed. Raise the authorization question in Open Questions, and check the controller-level rules before the rebuild carries these routes forward.
- [Specs written from the route file alone can miss behavior set in controllers or middleware] → Limit the requirements to dispatch and identification. Cross-reference controller rules for enforcement.
- [RULE-066 was demoted from P0 and its priority is unconfirmed] → Treat it as an API-design inventory until an SME confirms the priority.
- [Both rules are Medium confidence] → Keep the requirement wording to what the cited lines show, and list the open items below.

## Rule Details

- RULE-065 → Unprefixed duplicate resources (comments, tags, articles) → config/routes.rb:2-4
- RULE-066 → Public API route surface for auth, users and profiles → config/routes.rb:5-23

## Open Questions

- **RULE-065 (suspected defect, Medium confidence):** The unscoped full-CRUD resources for comments, tags and articles look like leftover generator output. They may expose write operations outside the `/api` namespace and may bypass the intended API contract. SME question: Are the unprefixed `/comments`, `/tags` and `/articles` routes intentionally public, and do their controllers enforce authorization?
- **RULE-065 (Medium confidence):** The articles resource is declared again under `/api` with param `:slug`, so the two routes identify articles differently. Is the difference intended, or an accident of the duplicate declaration?
- **RULE-066 (Medium confidence):** The panel demoted this rule from P0. The route map shows which endpoints exist but enforces no control, because the controller-level rules cover authentication and authorization. SME question: Confirm the priority. Is this rule an API-design inventory only?
- **RULE-066 (Medium confidence):** Authentication and authorization are not enforced in the routes file, and the controllers were not read. Which controller-level rules cover each `/api` endpoint?
