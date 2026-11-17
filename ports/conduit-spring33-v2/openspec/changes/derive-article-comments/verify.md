# Verify — derive-article-comments

## Build

`./gradlew clean build`: BUILD SUCCESSFUL, 244 tests green. Per-row commands are in tests/test-plan.md.

## What was built

- core: `CommentService` (list, create, delete), `CommentDetails`; `CommentRepository` gains `save`, `findAll`, `findByIdAndAuthorId`, `delete` (core tests use a new `InMemoryCommentRepository`).
- persistence: `CommentJpaRepository.findAllByOrderByIdAsc` with `@EntityGraph("author")` (one query for any number of comments), `findByIdAndAuthorId`; adapter flushes on save/delete.
- api: `CommentsController`: `GET`/`POST /api/articles/{slug}/comments`, `DELETE /api/articles/{slug}/comments/{id}`; `CreateCommentRequest(String body)` (top-level body only); `CommentView` (body, article_id, created_at, updated_at, author, following — no id/user_id) and `MultipleCommentsResponse`; root `/comments` routes (RULE-052).

## Parity (`scripts/parity.sh openspec/changes/derive-article-comments`)

| Key | Verdict |
|---|---|
| RULE-003, 015, 023, 046 | same |
| RULE-024, 031 | meets (the unknown-article 404 bodies differ; status only) |

RULE-023 had a hand act (the comment JSON omits the id). Override added in `.derive-spec/parity/adapters/act.py`: it reads the id from the create response's `Location` header, then deletes as another user (404), as the author (204), again (404), and lists. Also closes `derive-user-accounts` RULE-039 (`meets`).

## Legacy probes matched

| Request | Legacy | Port |
|---|---|---|
| create `{"body": "x"}` | 201, bare comment, `Location: <base>/comments/<id>` | same |
| `{"comment": {"body": ...}}`, `{}`, `{"body": ""}` | 422 `{"body":["can't be blank"]}` | same |
| `{"body": 123}` | 201, body "123" | same (Jackson scalar coercion) |
| unknown slug (list, create, delete) | 404 | 404 |
| list | every comment in the system, `following` false | same |
| author self-follows, then comments | `following: true` | same |
| delete another user's comment / unknown id / `abc` | 404, row kept | 404, row kept |
| delete own comment through another article's slug | 204 | 204 |
| PUT or GET `.../comments/1` | 404 | 404 |
| no token | 401 | 401 |
| root GET/POST `/comments`, DELETE `/comments/1` | 404 (401 without token) | same |

## Contract vs mechanism — where it bends

- 404 on these routes: a controller-local `@ExceptionHandler(NotFoundException)` (the article routes keep 500), plus one for `MethodArgumentTypeMismatchException` so a non-numeric id is "no such comment". Legacy's `find("1abc")` would cast to 1 (Ruby number parsing); not reproduced: `1abc` is 404.
- 422 is the bare field map (legacy renders `comment.errors`), like the article routes.
- The `Location` URL is built with `ServletUriComponentsBuilder` from the request's base, as Rails' `url_for` does.
