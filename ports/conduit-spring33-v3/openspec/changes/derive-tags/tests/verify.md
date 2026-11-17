# Verification — derive-tags

## Harness run

Port on :8083 (default profile, secret only in the process environment).
`scripts/parity.sh openspec/changes/derive-tags`: worst exit 0, all verdicts recorded.

| Key | Verdict | Note |
|---|---|---|
| RULE-042 | same | `GET /api/tags` without a token: 200 `{"tags":[...]}`. |
| RULE-046 | meets | `tagList: ["r004tag","r004tag"]` is stored as two `articles_tags` rows and rendered twice. |

## Parity status

2 rules, 2 covered, no missing or stale verdicts; 4 ledger rows, 4 proven; closed.

## Test-first record

| Test | First run |
|---|---|
| `TagsControllerTest` (no token, valid token, garbage token: same full list) | green at once — `TagsController` and the open route already existed |
| `ArticleTagAssociationTest.duplicateArticleTagPair_isAccepted` | green at once (V1 had no unique pair) |
| `ArticleTagAssociationTest.association_hasNoIndexOrConstraintOnArticleOrTag` | **red**: V1 created a working `index_articles_tags_on_article_id_and_tag_id` |

Fix: `V2__articles_tags_without_index.sql` drops that index (V1 is already applied to `conduit_v3`, so
a new migration rather than an edit). Green after.

## Test suite

`./gradlew build`: BUILD SUCCESSFUL, 278 tests, 0 failures.

## Documentation (task 2.4)

There is no docs folder in the port. The facts are recorded where a maintainer meets them: the V2
migration header and the `Article` javadoc say that duplicate article/tag pairs are not prevented,
that consumers must not assume uniqueness, and that preserve-or-correct (design.md Open Questions)
is undecided.

## Findings

- Legacy's `articles_tags` index is on two string literals (checked in the legacy SQLite schema), so
  it indexes nothing. V1 had kept a working pair index as the "intent"; the spec (SHALL have no
  effective index) and task 2.2 (no corrective index) win, so it is dropped. This costs lookup speed
  on `articles_tags` (tag filter, tag names per page) until the SME answers the open question.
- Tag order: legacy `Tag.pluck(:name)` comes back in name (byte) order from SQLite's unique index;
  probe with `B…`, `_…`, `a…` names confirmed it; the port sorts by name in a C-collation database.

DECISION: PASS
