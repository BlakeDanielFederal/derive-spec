# Verify — derive-user-accounts

## Build

`./gradlew clean build`: BUILD SUCCESSFUL, 103 tests green (core 18, persistence 42, api 43). Per-row
commands are in tests/test-plan.md.

## What was built

- server:api `controller/UsersController` (POST /api/users -> 201 `{"user":{...}}`, no token) and
  `controller/CurrentUserController` (GET /api/user, PUT /api/user). Request records `RegisterUserRequest`
  / `UpdateUserRequest` (`@NotNull UserParams user`; a missing envelope is 400, as legacy's
  ParameterMissing); response records `UserResponse` / `UserView` (whitelist: email, username, bio, image —
  RULE-050). Nothing else is mapped on the users resource, so GET /api/users, GET/DELETE /api/users/:id and
  PATCH /api/user are 404.
- core `UserService.update(userId, UserUpdate)`: supplied fields replace stored ones; the password is
  required on every update (422 `{"password":["can't be blank"]}` without it) and re-digested; username and
  email must stay present; uniqueness is not re-checked on update (RULE-016, create-only, so a clash hits
  the unique index and answers 500 like legacy). Passwords over 72 bytes are a 422 (BCrypt limit, as
  has_secure_password).
- core `AccountDeletionService` + ports `ArticleRepository`, `CommentRepository` (persistence adapters with
  Spring Data derived deletes): deleting a user deletes their comments, then their articles (with the
  articles' tag/favorite links), then the user. Not exposed over HTTP (legacy has no route).

## Parity (`scripts/parity.sh openspec/changes/derive-user-accounts`)

| Key | Verdict |
|---|---|
| RULE-016, 026, 027, 050 | same |
| RULE-054, 055 | meets (404 bodies differ; status-only by checks.py) |
| RULE-039 | failed (deferred): the act needs POST /api/articles, comments and DELETE /api/articles/:slug (`derive-article-authoring`, `derive-article-comments`). The schema part is proven by ReferentialIntegrityTest and AccountDeletionTest. |
| RULE-020 | no action (no HTTP route deletes a user); proven by the core and persistence AccountDeletionTest. |

Act correction: the RULE-026 drafted act sent PUT /api/user without the password and expected 200; legacy
answers 422 (the legacy-only check recorded `contradicts`). The rule and D4 are right, the act was not: its
update step now sends the password (`parity/acts.json`), legacy now `holds`, verdict `same`. The
no-password 422 is covered by tests (failedUpdateReturns422WithTheBareErrorsMap, updateWithoutPasswordIsRejected,
UserAccountsEndToEndTest).

## Contract vs mechanism — where the design bends

- Two 422 shapes: registration `{"errors":{field:[...]}}` (global advice), update the bare map
  `{field:[...]}` (legacy renders `@current_user.errors`). The update shape is a controller-local
  `@ExceptionHandler` in `CurrentUserController`, the smallest Spring construct for a per-route shape.
- Password-on-update is a domain validation rule, not params-wrapper emulation. Legacy's wrapping of
  top-level fields into `user` is not reproduced: the port requires the `user` envelope (missing -> 400).
- Spec says GET /api/users/:id runs "the user show action"; legacy routes it but defines no action, so it
  answers 404 for everyone. The port keeps the observable 404 by not mapping it.
- An explicit `null` in the update body leaves the field unchanged (records cannot tell absent from null);
  legacy would store null. Not covered by any act; noted for the SME.
- Deletion order is comments, then articles, then user; legacy destroys articles first, which fails on the
  user's own comments on their own articles. Other users' comments on the user's articles still block the
  deletion through the foreign key, as in legacy (no cleanup the spec does not assert).

## Parity re-run after derive-profiles-following and derive-article-authoring (2026-11-17)

| Key | Verdict |
|---|---|
| RULE-016, 026, 027, 050 | same |
| RULE-054, 055 | meets |
| RULE-039 | failed (deferred): the act's comment step (`POST /api/articles/:slug/comments`) answers 404 until `derive-article-comments`, so no comment blocks the delete and the port answers 204 where legacy answers 500. |

## Parity re-run after derive-article-discovery, -favorites and -comments (2026-11-17)

`scripts/parity.sh` was re-run on this change with the list, feed, favorite and comment routes in place. RULE-039: `meets` (the comment now blocks the article delete with a 500 on both sides; 500 bodies are compared by status only). RULE-054, RULE-055 `meets`, the rest `same`. RULE-020 has no HTTP action (unchanged).
