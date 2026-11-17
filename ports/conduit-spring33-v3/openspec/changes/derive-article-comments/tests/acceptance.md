<!-- exported by ds2 handoff from run run-20261117-133415 at 2026-11-17T13:58:37+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-article-comments

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-007 — Comment creation reject path

Given: A request to comment on an article
When: The comment is saved
Then: Success returns the comment JSON with 201 and a location. Failure returns errors with 422.

Edge cases: Only body is permitted from the request params
Citation: `app/controllers/comments_controller.rb:11-15`
Anchor: CommentsController.create

## RULE-008 — Article must exist for comment actions

Given: A comment request with an article_slug
When: No article has that slug
Then: find_by_slug! raises a not-found error, which normally maps to 404 depending on the app's handling

Edge cases: none
Citation: `app/controllers/comments_controller.rb:24-26`
Anchor: CommentsController.set_article!

## RULE-028 — Only the author can delete a comment

Given: A logged-in user requests deletion of a comment id
When: The comment is in the user's own comments
Then: The comment is destroyed (hard delete, no status or soft-delete flag)

Edge cases: The comment's article is not checked against the slug in the URL. A user's comment on any article can be deleted through any article's URL.; No explicit response body is rendered
Citation: `app/controllers/comments_controller.rb:19-19`
Anchor: CommentsController.destroy

## RULE-035 — Comment listing is unscoped

Given: A request to list comments for an article
When: Index is called
Then: All comments are returned under the key comments, without the article filter

Edge cases: The model's as_json override takes the current_user as a second argument, but this render does not pass it, so author and following are not added per comment
Citation: `app/controllers/comments_controller.rb:4-6`
Anchor: CommentsController.index

## RULE-036 — Comment authorship stamped from the current user

Given: A request to create a comment
When: The comment is built
Then: user_id is set to the current user's id and the comment is attached to the article found by slug

Edge cases: user_id from the client is ignored because only body is permitted
Citation: `app/controllers/comments_controller.rb:9-9`
Anchor: CommentsController.create

## RULE-045 — Comment JSON hides ids and adds author and following flag

Given: A comment is serialized with a current user
When: as_json is called
Then: id and user_id are excluded. author is the comment's user. following is true if the author's following list includes the current user.

Edge cases: With a nil current_user, following is true only if the following list contains nil, so it is effectively false
Citation: `app/models/comment.rb:7-12`
Anchor: Comment.as_json
