# Verify — derive-user-account-management

Date: 2026-11-16. Stack: Java 21, Spring Boot 3.3.13, local PostgreSQL 16 (`conduit_test`).

## What was built

| Endpoint / piece | Class | Legacy |
|---|---|---|
| POST /api/users (auth skipped): 201 `{"user":{...}}` + `Location: /api/users/:id`; 422 `{"errors":{...}}` | `io.conduit.user.UsersController#create` | `UsersController#create` |
| GET /api/user: `{"user":{...}}` | `UsersController#current` | `UsersController#current` |
| PUT /api/user: 200 `{"user":{...}}`; 422 with the **bare** errors hash | `UsersController#update` | `UsersController#custom_update` |
| GET /api/users/:id: 404 with or without a token (legacy routes it, but there is no show action) | `UsersController#show` | `resources :users, only: [:show, :create]` |
| `params.require(:user).permit(...)` incl. Rails' JSON params wrapper | `io.conduit.user.UserParams` | ActionController params |
| Public representation: username, email, image, bio only | `io.conduit.user.UserJson` | `User#as_json` |
| Destroy cascade | `io.conduit.user.UserService#destroy` | `has_many :articles/:comments, dependent: :destroy` |

## Commands

| Check | Command | Result |
|---|---|---|
| Each test-plan row (6) | the per-test command in its Proof column | each passed on its own |
| Full build | `./gradlew build` | BUILD SUCCESSFUL, 99 tests, 0 failures |
| Parity | `scripts/parity.sh openspec/changes/derive-user-account-management --scenario RULE-008` (and RULE-029, RULE-056) | all `same` |

Red before green: the four test classes were first red by compilation (UsersController, UserJson,
UserParams moved aside; `UserService#destroy` stubbed), then green.

The harness is run per scenario because RULE-033 has no action: a whole-change run stops with a setup
error on the first key without one. RULE-033 is **not HTTP-observable** (legacy has no endpoint that
deletes a user); `UserDestroyTest` covers it, so `ds2 parity status` lists it as missing.

## Legacy behaviors kept (checked against the running legacy app)

- Unknown attributes (`id`, `token`, `password_digest`, `admin`) are ignored on registration and update;
  an `id` in the update body does not change which account is updated.
- A body without a `user` key is wrapped from the top-level User column names; `password` is not a
  column, so `{"username","email","password"}` at top level gives 422 password can't be blank. A missing
  or empty `user` is 400 (body is Spring's default error JSON, not Rails' debug page).
- The password is required on every update (`{"user":{"bio":"x"}}` → 422 `{"password":["can't be blank"]}`)
  and can be changed with no current-password check (RULE-029 open question kept).
- Duplicate email/username on update is not validated (uniqueness `on: :create`): the unique index
  answers 500, as legacy's RecordNotUnique does.
- Email stays in the public representation (RULE-056 confirmation question kept).

## Deviations and notes

- Tasks 2.1, 3.1 and 4.1 ask for a recorded human decision in design.md. design.md may not be edited
  by this agent; the operator's standing decision (keep legacy behavior for unanswered SME questions)
  is what was applied, and the tasks were ticked on that basis.
- **RULE-033 destroy order** follows Rails: each article destroyed through JPA (its articles_tags and
  articles_users rows go with it), then each of the user's comments, then the user's followers rows in
  both directions, then the user. Favourites the user gave (articles_users rows naming the user) stay,
  as in legacy. Surprise: Article `has_many :comments` has no dependent option, so a user whose article
  has **any** comment (even their own) cannot be destroyed — the comments.article_id foreign key
  aborts and everything rolls back (SQLite enforces the FK in Rails 7). The port reproduces this
  (`UserDestroyTest.anArticleWithCommentsBlocksTheDestroyAndNothingIsRemoved`); it could not be checked
  on the running legacy app because no endpoint deletes a user.
- JSON key order after an update differs from legacy (Rails moves written attributes first, e.g.
  `{"bio":...,"username":...}`); the port always uses column order. Parity compares objects by key, so
  this is `same`.
