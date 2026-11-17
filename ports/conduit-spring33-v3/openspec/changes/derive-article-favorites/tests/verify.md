# Verification — derive-article-favorites

## Harness run

The port ran on :8083 (default profile, a freshly generated secret only in the process
environment). `scripts/parity.sh openspec/changes/derive-article-favorites`: worst exit 0, every
verdict recorded by `ds2 parity record --stdin .`, none rejected, none failed.

| Key | Verdict | Note |
|---|---|---|
| RULE-003 | meets | Create shows `favorited:false, favoritesCount:0`; favorite shows `true, 1`, `tagList` present, no `id`/`user_id`. |
| RULE-018 | meets | Repeated favorite keeps one `articles_users` row. |
| RULE-019 | meets | |

## Parity status

`ds2 parity status . --json`: 3 rules, 3 covered, no missing or stale verdicts; 9 ledger rows,
9 proven, 0 red, 0 unproven, 0 orphaned; closed.

## Test-first record

The favorite code (`FavoritesController`, `ArticleService.favorite/unfavorite/describe`,
`ArticleAssembler`) already existed from the publishing change. The tests were written first and run
before any code was touched:

| Test | First run |
|---|---|
| `ArticleFavoritesTest` (core, 10 tests: every RULE-018/019/003 row) | green at once — the code existed |
| `FavoritesControllerTest` (MockMvc, 8 tests: routes, 401, unknown slug 500, JSON shape) | green at once — the code existed |
| `FavoriteConcurrencyIntegrationTest` (task 1.4, `@SpringBootTest` + PostgreSQL, 8 parallel favorites x 5 rounds) | **red**: 8 rows for one user/article pair |

Fix for the red test: `ArticleService.favorite` now loads the article with
`ArticleRepository.findBySlugForUpdate` (`@Lock(PESSIMISTIC_WRITE)` + `@EntityGraph(author)` on a
derived Spring Data query, i.e. `SELECT ... FOR UPDATE`), so favorites of one article run one after
another and the set-add sees the earlier favorite. Green after that. A first version without the
author fetch broke `ArticleFlowIntegrationTest` (lazy author outside the transaction); fixed by the
entity graph.

## Test suite

`./gradlew build`: BUILD SUCCESSFUL, 278 tests, 0 failures (spotless, checkstyle, `-Werror`).

## Legacy probes (curl on :3000)

| Case | Legacy | Port |
|---|---|---|
| Favorite (author or other), repeat | 200, article, count unchanged on repeat | same |
| Unfavorite, never favorited / repeat | 200, article, nothing changes | same |
| Favorite/unfavorite unknown slug | 500 | 500 (`ArticleNotFoundException`, as all article routes) |
| No token | 401 `{"errors":"Unauthorized"}` | same |
| Lists | `favorited` always false (rendered without viewer) | same (kept from the publishing change) |

## Findings

- Task 1.2 (persistence-level unique constraint on the pair) was **not** applied, deliberately: the
  legacy schema has a plain index on `articles_users (article_id, user_id)` and the setup change's
  RULE-023 test pins "the store accepts a duplicate pair"; the schema is part of the contract here.
  Concurrency safety comes from the row lock instead (task 1.4 test). If the SME wants the unique
  index, it is one Flyway migration plus flipping `FavoritePairsTest`.
- Unfavorite removes every row for the pair (legacy `users.delete` does too).

DECISION: PASS
