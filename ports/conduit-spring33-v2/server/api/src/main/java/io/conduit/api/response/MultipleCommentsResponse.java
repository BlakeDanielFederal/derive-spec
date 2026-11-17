package io.conduit.api.response;

import java.util.List;

/** {@code {"comments": [...]}}: the comment listing (RULE-046). */
public record MultipleCommentsResponse(List<CommentView> comments) {}
