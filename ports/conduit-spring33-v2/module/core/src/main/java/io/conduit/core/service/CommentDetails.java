package io.conduit.core.service;

import io.conduit.core.model.Comment;
import io.conduit.core.model.User;

/**
 * A comment with everything its representation needs, read inside the transaction: the author and
 * the legacy {@code following} flag (RULE-003: whether the comment's author follows the viewer).
 */
public record CommentDetails(Comment comment, User author, boolean following) {}
