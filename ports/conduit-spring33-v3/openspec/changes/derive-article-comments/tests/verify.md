# Verification — derive-article-comments

## Harness run

Port on :8083 (default profile, secret only in the process environment).
`scripts/parity.sh openspec/changes/derive-article-comments`: worst exit 0, all verdicts recorded.

| Key | Verdict | Note |
|---|---|---|
| RULE-007 | meets | 201 with the comment; the `blank_body` case is 422 `{"body":[...]}`. |
| RULE-008 | meets | Unknown slug: list and create both 404. |
| RULE-028 | meets | Acted by hand (`.derive-spec/parity/adapters/act.py`, `OVERRIDES = {"RULE-028"}`): the comment id is read from the create response's `Location` header, which the port sets to `http://host/comments/{id}` as legacy does. Other user's delete 404, owner's delete 204. Override unchanged and working. |
| RULE-035 | meets | The list for an article without comments still holds the other article's comment. |
| RULE-036 | meets | A client `user_id` is ignored; the author is the token's user. |
| RULE-045 | meets | No `id`/`user_id`; `author` and `following:false`. |

The setup change's RULE-025 (comment create through the API), which waited for this change, now meets.

## Parity status

6 rules, 6 covered, no missing or stale verdicts; 14 ledger rows, 14 proven; closed.
(`evidence.stale: 1` is the legacy-check evidence for RULE-045 from the run, not a port verdict.)

## Test-first record

The previous agent had only the top-level `/comments` routes. All tests below were written first and
run before any code: `CommentServiceTest` (core), `CommentQueriesTest` (PostgreSQL),
`CommentsControllerTest` (MockMvc) and `CommentFlowIntegrationTest` (`@SpringBootTest`) — all **red**
(compilation failed: `CommentService`, `CommentDetails`, `NotFoundException`,
`InMemoryCommentRepository`, `Comment.getArticleId`, `CommentRepository.findAll/findByIdAndAuthor`
did not exist). After implementing, one web-slice assertion (`created_at` is a string) failed because
the in-memory repositories have no JPA auditing; that check moved to the end-to-end test. Then all
green.

## Test suite

`./gradlew build`: BUILD SUCCESSFUL, 278 tests, 0 failures.

## Legacy probes (curl on :3000) and the port

| Case | Legacy | Port |
|---|---|---|
| Create `{"body":"x","user_id":1}` | 201, `Location: http://host/comments/{id}`, `{body, article_id, created_at, updated_at, author, following}` | same (`ServletUriComponentsBuilder` for the Location) |
| Create `{"body":""}`, `"  "`, `{}`, no body, `{"comment":{"body":..}}` | 422 `{"body":["can't be blank"]}` | same (`@RequestBody(required=false)` + domain validation) |
| Create `{"body":5}` | 201, body `"5"` | same (Jackson scalar coercion) |
| Unknown slug: list, create (even blank), delete | 404 | 404 (`NotFoundException` in the advice) |
| List | **every** comment, id order; each **with** `author` and `following:false` | same |
| Delete another user's comment / unknown id / non-numeric id | 404 | 404 |
| Delete own comment via another article's slug | 204, row gone | same |
| No token on any comment route | 401 | 401 |

## Mechanism and contract choices

- Core `CommentService` (article precondition, body validation, author from the principal,
  author-scoped hard delete, following = comment author follows the viewer, legacy direction), wired
  as a bean like the other domain services. `CommentRepository` gained `findAll()` (one query with
  `@EntityGraph(author)`, checked with Hibernate statistics), `findByIdAndAuthor` and `delete`.
- `Comment` maps `article_id` a second time as a read-only column so the JSON's `article_id` needs no
  article load.
- A core `NotFoundException` maps to 404 in the single `@RestControllerAdvice`; unknown slugs on the
  article/favorite routes stay `ArticleNotFoundException` → 500 (their legacy status).
- Records: `CreateCommentRequest(body)`, `CommentView` (`@JsonProperty` for `article_id`,
  `created_at`, `updated_at`), `MultipleCommentsResponse`.

## Findings

- Spec RULE-035 says listed comments carry no author details. Legacy does render `author` in the list
  (Rails passes options through to each element; only the viewer is missing, so `following` is
  false). The port matches the observed legacy contract; the test-plan row "Listed comments lack
  author details" is proven by `listedComments_areRenderedWithoutTheViewer`, which asserts the
  observable part (`following` false even when the author follows the reader). The spec text should
  be corrected.
- `article_id` appears in the comment JSON (legacy `except: [:id, :user_id]` keeps it); kept.
- Not matched (outside every act, Rails params mechanisms): a form-encoded body is 415 in the port
  (legacy 201); a JSON array as `body` is 400 (legacy 422).

DECISION: PASS
