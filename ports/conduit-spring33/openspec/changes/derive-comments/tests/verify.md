# Verify — derive-comments

Date: 2026-11-16. Stack: Java 21, Spring Boot 3.3.13, local PostgreSQL 16 (`conduit_test`).

## What was built

| Endpoint / piece | Class | Legacy |
|---|---|---|
| GET /api/articles/:article_slug/comments[.:format]: `{"comments": Comment.all}` | `io.conduit.comment.CommentsController#index`, `CommentJson#all` | `CommentsController#index` |
| POST /api/articles/:article_slug/comments[.:format]: 201, `Location: <base>/comments/:id`, bare comment JSON; 422 bare errors | `CommentsController#create`, `CommentService#create` (existing) | `CommentsController#create` |
| DELETE /api/articles/:article_slug/comments/:id[.:format]: 204 no body; 404 unless the id is one of the current user's comments | `CommentsController#destroy`, `CommentService#destroyOwn` | `CommentsController#destroy` |
| Comment JSON: body, article_id, created_at, updated_at, author, following | `io.conduit.comment.CommentJson` | `Comment#as_json` |

## Commands

| Check | Command | Result |
|---|---|---|
| Each test-plan row (8) | the per-test command in its Proof column | passed |
| Full build | `./gradlew build` | BUILD SUCCESSFUL, 158 tests, 0 failures |
| Parity | `scripts/parity.sh openspec/changes/derive-comments` | RULE-003, 024, 027, 052 all `same` |

Red before green: `CommentsApiTest` ran 8/8 red against the tree without this change (no
controller), then green. Acts: `.derive-spec/parity/adapters/acts_comments.py`.

## Legacy behavior confirmed by probing and kept (keep-by-default; open questions unanswered)

- **index** returns every comment of every article, in id order, each with `following: false`
  (serialized with no viewer); the slug is still looked up (unknown: 404).
- **create** permits only a top-level `body` (`params.permit(:body)`): `{"comment":{"body":..}}`
  alone is 422 `{"body":["can't be blank"]}` (the params wrapper copies body into `comment` but
  does not remove the top-level key, so `{"comment":..,"body":"top"}` creates "top"). Scalars are
  cast to the string column (5 -> "5", true -> "t"); arrays/objects are not permitted (422).
  `user_id`/`article_id`/`id` in the payload are ignored. A `body` query parameter is accepted too
  and wins over the JSON body (Rails merges query parameters over request parameters; probed).
- **following** = the comment author's following list includes the viewer. On create the viewer IS
  the author, so it is true only when the author follows themself (self-follow is allowed).
- **destroy**: the id is cast like `to_i` ("3abc" -> 3; "abc" -> not found); the article in the URL is
  not checked against the comment. Another user's / unknown id -> RecordNotFound -> 404.
- Unknown article slug -> 404 (`find_by_slug!`) in all three actions; no token -> 401.
- `Location` uses the top-level `resources :comments` route (`/comments/:id`), which the API does
  not serve in this port either way (not part of this change).

## Not compared / notes

- The harness sees only status and body, so the Location header is covered by the JUnit test only.
- Legacy SQLite reuses the id of a deleted newest row (no AUTOINCREMENT); PostgreSQL does not. The
  acts avoid that sequence; it is a storage difference, not reproduced.
