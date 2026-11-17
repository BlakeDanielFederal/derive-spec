package io.conduit.core.service;

import io.conduit.core.model.Comment;

/**
 * A comment with what its representation needs besides its own row: whether its author follows the
 * viewer (RULE-045; false without a viewer).
 */
public record CommentDetails(Comment comment, boolean following) {}
