<!-- exported by ds2 handoff from run run-20261117-023154 at 2026-11-17T02:58:21+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-article-comments

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-003 — Comment JSON with author following flag

Given: A comment and a current user
When: it is serialized
Then: following = user.following.include?(current_user); id and user_id are excluded

Edge cases: none
Citation: `app/models/comment.rb:7-12`
Anchor: Comment#as_json

## RULE-015 — Comment body required on create

Given: A new comment
When: body is blank
Then: Validation fails

Edge cases: An update may blank the body.
Citation: `app/models/comment.rb:2-2`
Anchor: Comment

## RULE-023 — Comment deletion limited to own comments

Given: A comment id
When: A user deletes it
Then: The comment is destroyed through the current user's comments association.

Edge cases: The comment is looked up through the user's own comments, so another user's comment is not found. The error path is not handled explicitly.
Citation: `app/controllers/comments_controller.rb:18-20`
Anchor: CommentsController.destroy

## RULE-024 — Comment creation attributed to current user

Given: An existing article slug and a comment body
When: A comment is posted
Then: The comment is created with the current user as author and 201 is returned. If validation fails, the response is 422 with the errors.

Edge cases: An unknown article slug raises RecordNotFound, which Rails turns into 404.
Citation: `app/controllers/comments_controller.rb:8-16`
Anchor: CommentsController.create

## RULE-031 — Comment belongs to user and article

Given: A comment
When: it is saved without a user or article
Then: Validation fails (belongs_to required by default, assuming the Rails default config)

Edge cases: none
Citation: `app/models/comment.rb:4-5`
Anchor: Comment

## RULE-046 — Comment listing returns all comments

Given: An article slug
When: Comments are listed
Then: Comment.all is returned.

Edge cases: 
Citation: `app/controllers/comments_controller.rb:4-6`
Anchor: CommentsController.index
