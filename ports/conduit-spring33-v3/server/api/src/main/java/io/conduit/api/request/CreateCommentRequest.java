package io.conduit.api.request;

/**
 * {@code POST /api/articles/:slug/comments}: {@code {"body": "..."}}, top level and unwrapped, as
 * legacy reads it. Only the body is bound; any other field (a {@code user_id}, an {@code id}) is
 * ignored (RULE-007, RULE-036). A blank or missing body is the domain's 422.
 */
public record CreateCommentRequest(String body) {}
