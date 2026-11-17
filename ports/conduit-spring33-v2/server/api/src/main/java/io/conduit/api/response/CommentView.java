package io.conduit.api.response;

import com.fasterxml.jackson.annotation.JsonFormat;
import com.fasterxml.jackson.annotation.JsonProperty;
import io.conduit.core.model.Comment;
import io.conduit.core.service.CommentDetails;
import java.time.Instant;

/**
 * The legacy comment representation (RULE-003): the comment's columns except id and user_id, the
 * author (public user fields) and {@code following}. Timestamps are UTC ISO-8601 with milliseconds.
 */
public record CommentView(
    String body,
    @JsonProperty("article_id") Long articleId,
    @JsonProperty("created_at")
        @JsonFormat(pattern = "yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", timezone = "UTC")
        Instant createdAt,
    @JsonProperty("updated_at")
        @JsonFormat(pattern = "yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", timezone = "UTC")
        Instant updatedAt,
    UserView author,
    boolean following) {

  public static CommentView of(CommentDetails details) {
    Comment comment = details.comment();
    return new CommentView(
        comment.getBody(),
        comment.getArticle().getId(),
        comment.getCreatedAt(),
        comment.getUpdatedAt(),
        UserView.of(details.author()),
        details.following());
  }
}
