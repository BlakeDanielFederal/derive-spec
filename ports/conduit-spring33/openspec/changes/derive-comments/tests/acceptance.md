<!-- exported by ds2 handoff from run run-20261116-035827 at 2026-11-16T04:24:14+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-comments

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-003 — Comment representation with author following flag

Given: A comment and an optional viewer
When: The comment is serialized
Then: id and user_id are omitted. author = user. following = whether the comment author's following list includes current_user.

Edge cases: With no current_user, following is false
Citation: `app/models/comment.rb:7-12`
Anchor: Comment#as_json

## RULE-024 — Users delete only their own comments

Given: Comment id
When: Id is in the current user's comments
Then: Comment destroyed

Edge cases: Another user's comment id raises RecordNotFound (likely 404) rather than an explicit rejection; the article is not checked against the comment
Citation: `app/controllers/comments_controller.rb:18-20`
Anchor: CommentsController.destroy

## RULE-027 — Comment creation attributed to current user

Given: Article by slug and body
When: Save succeeds
Then: 201 with comment

Edge cases: none
Citation: `app/controllers/comments_controller.rb:8-16`
Anchor: CommentsController.create

## RULE-052 — Comment list returns all comments

Given: An article slug
When: Index is requested
Then: All comments from all articles are returned

Edge cases: none
Citation: `app/controllers/comments_controller.rb:4-6`
Anchor: CommentsController.index
