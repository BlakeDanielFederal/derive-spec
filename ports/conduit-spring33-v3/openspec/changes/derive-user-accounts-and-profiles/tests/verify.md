# Verification — derive-user-accounts-and-profiles

## Harness run

The port ran on :8083 with the default profile and a secret set only in the environment (see the authentication change's verify.md). The command was `scripts/parity.sh openspec/changes/derive-user-accounts-and-profiles`, and its worst exit was 0.

| Key | Verdict | Note |
|---|---|---|
| RULE-016 | meets | Both cases: the update, and `no_password`, which gives 422 with an unwrapped `{"password":[...]}`. |
| RULE-020 | no act (hand) | No endpoint deletes a user. Proven at record level by `UserRemovalTest` against PostgreSQL. |
| RULE-038 | meets | 201, then the duplicate gets 422 `{"errors":{...}}`. |
| RULE-039 | meets | |
| RULE-043 | meets | |

`ds2 parity status`: 10/10 test rows proven. `missing: [RULE-020]` because it is a hand key.

## Test suite

`./gradlew build`: BUILD SUCCESSFUL, 159 tests, 0 failures. `AccountFlowIntegrationTest` (`@SpringBootTest`, PostgreSQL) runs the whole flow: sign up, log in, call `GET /api/user` with the token, update, check the stored row, then log in with the new password.

## Mechanism and contract choices

- **One user shape (RULE-039).** `UserView(email, username, bio, image)` is the only rendering of a user, nulls included. `UserResponse` wraps it as `{"user":...}`. The login response puts it at the top level with `@JsonUnwrapped`, next to `token`.
- **Sign-up (RULE-038).** `RegisterUserRequest(@NotNull @Valid Params user)`. The response is 201 with `Location: /api/users/{id}`, as legacy sends, and has no token. A missing or `null` user payload gives 400, through `@Valid` and the advice's 4xx passthrough. So does an empty one (`{"user":{}}`), through an `@AssertTrue isGiven()` on the params. Legacy answers 400 for both. Field rules stay in `UserService.register` and give 422.
- **Two 422 shapes.** The advice renders a domain `ValidationException` as the bare field map. That is the shape for update, articles and comments. Sign-up alone wraps the map in `{"errors": ...}`. That envelope is a controller-local `@ExceptionHandler` in `UsersController`, so no global branching is needed.
- **Update (RULE-016).** `PUT /api/user` always targets the `@AuthenticationPrincipal`. An `id` in the body is ignored. The password requirement is one line in `UserService.update` (`requirePresent("password", ...)`), next to the blank checks for username and email. It is ordinary domain validation, isolated so it can be relaxed later. The password is digested again on every update, as in legacy.
- **Absent versus null fields (bent).** Legacy changes only the fields that are sent. `"bio": null` clears the bio, an absent `bio` keeps it, and `"username": null` gives 422. Records with `Optional` cannot tell absent from null, because Jackson gives `Optional.empty()` for both. So `UpdateUserRequest.Params` uses `JsonNullable<String>`, a new dependency: `org.openapitools:jackson-databind-nullable:0.2.6`, registered by `JsonNullableJacksonModule`. Core receives `UserChanges` with `Optional<String>` fields, where a null field means "not given".
- **Uniqueness on update.** Legacy validates uniqueness only on create. On update, a clash hits the unique index and legacy answers 500. The port does the same: no check in `update`, and the `DataIntegrityViolationException` goes through the generic 500 (tested end to end). A 422 would be friendlier, but it would change the contract.
- **Cascade (RULE-020).** `UserRemovalService.remove(id)` is a core service with one transaction and no endpoint. It deletes the user's comments, then the other users' comments on the user's articles, then removes the user from `articles_users`, deletes the user's articles (Hibernate removes their `articles_tags` and `articles_users` rows), deletes the `followers` rows in either direction, and finally deletes the user. This bends legacy in two places, both noted for the SME. Legacy `Article has_many :comments` has no `dependent`, so destroying an article that others have commented on would fail on the foreign key in legacy. The port deletes those comments. Legacy also leaves the destroyed user's `articles_users` rows dangling, and the port removes them.
- **API note (task 3.3).** There is no API docs folder in the port. The update contract is documented on `CurrentUserController`: the password is required, and the 422 body is unwrapped.

## Not matched (edge, not in any act)

- `{"user":"x"}` (the user payload is a string): legacy answers 500 (`NoMethodError`), and the port answers 400 (unreadable body).
- `{"user":{"unknown":1}}`: legacy answers 422 (all fields blank), and the port answers 400 (empty payload). The port has no strong params, so unknown keys are simply ignored.
