package io.conduit.api.request;

/**
 * POST /api/articles/:slug/comments: {@code {"body": "..."}} at the top level, the only field read
 * (RULE-024); the author is the current user and the article comes from the slug. Presence of the
 * body is a domain rule (RULE-015).
 */
public record CreateCommentRequest(String body) {}
