package io.conduit.api.response;

import com.fasterxml.jackson.annotation.JsonProperty;
import io.conduit.core.model.Comment;
import io.conduit.core.service.CommentDetails;
import java.time.Instant;

/**
 * A comment as every comment endpoint renders it (RULE-045): its body, its article id and
 * timestamps (never its own id or user id), the author as the public user, and the following flag.
 */
public record CommentView(
    String body,
    @JsonProperty("article_id") Long articleId,
    @JsonProperty("created_at") Instant createdAt,
    @JsonProperty("updated_at") Instant updatedAt,
    UserView author,
    boolean following) {

  public static CommentView of(CommentDetails details) {
    Comment c = details.comment();
    return new CommentView(
        c.getBody(),
        c.getArticleId(),
        c.getCreatedAt(),
        c.getUpdatedAt(),
        UserView.of(c.getAuthor()),
        details.following());
  }
}
