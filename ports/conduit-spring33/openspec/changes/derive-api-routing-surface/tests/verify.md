# Verify — derive-api-routing-surface

Date: 2026-11-16. Stack: Java 21, Spring Boot 3.3.13, local PostgreSQL 16 (`conduit_test`).

## What was built

Legacy `config/routes.rb` uses `scope :api` (not `namespace`), so the unprefixed resources and the
`/api` routes reach the SAME controllers. Rails API-only apps generate no `new`/`edit` routes, so
each `resources` declares index, show, create, update (PUT/PATCH) and destroy. A declared route
whose action the controller lacks raises AbstractController::ActionNotFound (404) before any
before_action; an undeclared path/method is a RoutingError (404, `RoutingErrors` turns Spring's 405
into 404).

| Route (outside /api) | Legacy result (probed) | Port |
|---|---|---|
| GET /articles[.:format] | articles#index: 401 without token, else same listing as /api/articles | `ArticlesController#index` (extra mapping) |
| POST /articles[.:format] | articles#create: 401, else same as POST /api/articles | `ArticlesController#create` (extra mapping) |
| GET/PUT/PATCH/DELETE /articles/:id[.:format] | 401, else 500: `set_article!` reads `params[:slug]`, which this route never sets (`find_by_slug(nil)`); `/articles/new` and `/articles/feed` are show too | `ArticlesController#showById/updateById/destroyById` |
| GET /comments, POST /comments, DELETE /comments/:id | 401, else 404 (`find_by_slug!(nil)`: RecordNotFound) | `CommentsController#topLevelIndex/topLevelCreate/topLevelDestroy` |
| GET/PUT/PATCH /comments/:id | 404 before authorization (no show/update action) | unmapped (404) |
| GET /tags[.:format] | tags#index, public: `{"tags":[...]}` | `TagsController#index` (extra mapping) |
| POST /tags, GET/PUT/PATCH/DELETE /tags/:id | 404 (TagsController has only index) | unmapped (404) |
| /articles/:id/edit, /comments/:id/edit, /articles/:id/favorite | 404 RoutingError | unmapped (404) |

The `/api` surface (RULE-066) was already served by the earlier changes; the tests confirm it:
login, users#create, users#current, users#custom_update, favorite/unfavorite, feed, comments
index/create/destroy, profiles show/follow/unfollow, `/api/tags` index only. `GET /api/users/:id`
is routed but UsersController has no `show` action: 404 in legacy and in the port.

## Commands

| Check | Command | Result |
|---|---|---|
| Each test-plan row (9) | the per-test command in its Proof column | passed |
| Red first | `./gradlew test --tests 'io.conduit.config.ApiRoutingSurfaceTest'` before the controller mappings | 5 of 9 failed (all RULE-065 rows + one test-data mistake); the RULE-066 rows passed already (surface built by earlier changes) |
| Full build | `./gradlew build` | BUILD SUCCESSFUL |
| Parity | `scripts/parity.sh openspec/changes/derive-api-routing-surface` | RULE-065 `same`, RULE-066 `same` |

Acts: `.derive-spec/parity/adapters/acts_api_routing_surface.py` (40 + 34 requests; 404/500
bodies are legacy debug pages, so only their status is compared).

## Deviations / notes

- None from the design. Open Questions (intent and authorization of the unprefixed routes,
  identifier difference, RULE-066 priority) stay open; the port keeps legacy behavior
  (keep-by-default), including the always-500 member routes of `/articles/:id`.
- `PUT /api/user` without a password is 422 `{"password":["can't be blank"]}` in legacy
  (has_secure_password validation on update); already matched by the port.
